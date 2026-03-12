from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string
from django.db.models import Count

from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from .utils import evaluate_skillset_readiness, is_admin_user
from .models import SkillSet, PracticeQuestion, Attempt


def skillset_list(request):
    def format_hours(total_minutes):
        hours = total_minutes // 60
        minutes = total_minutes % 60
        return f"{hours}h {minutes}m"

    minutes_per_question = 2

    skillsets = SkillSet.objects.annotate(
        total_questions=Count("practice_questions", distinct=True)
    ).order_by("title")

    answered_by_skillset = {}
    correct_by_skillset = {}
    if request.user.is_authenticated:
        answered_rows = (
            Attempt.objects.filter(user=request.user, question__skill_set__in=skillsets)
            .values("question__skill_set")
            .annotate(answered=Count("question", distinct=True))
        )
        answered_by_skillset = {
            row["question__skill_set"]: row["answered"] for row in answered_rows
        }
        correct_rows = (
            Attempt.objects.filter(
                user=request.user,
                question__skill_set__in=skillsets,
                is_correct=True,
            )
            .values("question__skill_set")
            .annotate(correct=Count("question", distinct=True))
        )
        correct_by_skillset = {
            row["question__skill_set"]: row["correct"] for row in correct_rows
        }

    practice_items = []
    overall_total_questions = 0
    overall_answered_questions = 0
    admin_override = is_admin_user(request.user)

    for ss in skillsets:
        total = ss.total_questions or 0
        if admin_override:
            answered = total
            correct = total
        else:
            answered = answered_by_skillset.get(ss.id, 0)
            correct = correct_by_skillset.get(ss.id, 0)
        completion_percent = int((answered / total) * 100) if total else 0
        total_minutes = total * minutes_per_question
        answered_minutes = answered * minutes_per_question

        overall_total_questions += total
        overall_answered_questions += answered

        practice_items.append({
            "skillset": ss,
            "total_questions": total,
            "answered_questions": answered,
            "correct_questions": correct,
            "completion_percent": completion_percent,
            "total_minutes": total_minutes,
            "answered_minutes": answered_minutes,
            "total_hours_label": format_hours(total_minutes),
            "answered_hours_label": format_hours(answered_minutes),
            "status": "Completed" if total > 0 and answered >= total else (
                "In Progress" if answered > 0 else "Not Started"
            ),
        })

    overall_total_minutes = overall_total_questions * minutes_per_question
    overall_answered_minutes = overall_answered_questions * minutes_per_question

    return render(request, "practice/skillset_list.html", {
        "practice_items": practice_items,
        "overall_total_minutes": overall_total_minutes,
        "overall_answered_minutes": overall_answered_minutes,
        "overall_total_hours_label": format_hours(overall_total_minutes),
        "overall_answered_hours_label": format_hours(overall_answered_minutes),
    })

@login_required
def practice_start(request, skillset_id):
    skillset = get_object_or_404(SkillSet, pk=skillset_id)

    # 🔁 RESET PRACTICE IF USER CLICKS "RETRY"
    if request.GET.get("reset") == "1":
        Attempt.objects.filter(
            user=request.user,
            question__skill_set=skillset
        ).delete()

    # Move forward by unanswered questions, not only correct ones.
    answered = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
    ).values_list("question_id", flat=True)

    q = (
        PracticeQuestion.objects.filter(skill_set=skillset)
        .exclude(id__in=answered)
        .order_by("order", "id")
        .first()
    )

    if q:
        return redirect("practice:question", skillset_id=skillset.id, q_id=q.id)

    total = PracticeQuestion.objects.filter(skill_set=skillset).count()
    answered = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
    ).values("question_id").distinct().count()
    correct = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
        is_correct=True
    ).values("question_id").distinct().count()

    from .models import UserSkillProgress
    UserSkillProgress.objects.update_or_create(
        user=request.user,
        skill_set=skillset,
        defaults={"is_mastered": total > 0 and answered == total}
    )

    return render(request, "practice/completed.html", {
        "skillset": skillset,
        "total_questions": total,
        "correct_questions": correct,
        "score_percent": int((correct / total) * 100) if total else 0,
    })

@login_required
def question_view(request, skillset_id, q_id):
    skillset = get_object_or_404(SkillSet, pk=skillset_id)
    question = get_object_or_404(PracticeQuestion, pk=q_id, skill_set=skillset)

    # Count total/correct for progress indicator
    total = PracticeQuestion.objects.filter(skill_set=skillset).count()
    correct = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
        is_correct=True
    ).values("question_id").distinct().count()
    remaining = total - correct

    if request.method == "POST":
        sel = request.POST.get("choice")
        if not sel:
            return render(request, "practice/question.html", {
                "skillset": skillset,
                "question": question,
                "message": "Please select an answer before continuing.",
                "progress": {"total": total, "correct": correct, "remaining": remaining}
            })

        Attempt.objects.update_or_create(
            user=request.user, question=question,
            defaults={"selected": sel, "is_correct": sel == question.correct_answer},
        )

        # Always move to the next unanswered question (right or wrong).
        answered_ids = Attempt.objects.filter(
            user=request.user,
            question__skill_set=skillset,
        ).values_list("question_id", flat=True)

        next_q = (
            PracticeQuestion.objects.filter(skill_set=skillset)
            .exclude(id__in=answered_ids)
            .order_by("order", "id")
            .first()
        )

        if next_q:
            return redirect("practice:question", skillset_id=skillset.id, q_id=next_q.id)
        return redirect("practice:start", skillset_id=skillset.id)

    return render(request, "practice/question.html", {
        "skillset": skillset,
        "question": question,
        "progress": {"total": total, "correct": correct, "remaining": remaining}
    })

class SkillSetReadinessView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, skillset_id):
        skillset = SkillSet.objects.get(pk=skillset_id)
        status = evaluate_skillset_readiness(request.user, skillset)

        # Return HTML for HTMX
        html = render_to_string("practice/partials/readiness_result.html", {
            "status": status
        })
        return HttpResponse(html)
