from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import Attempt, PracticeQuestion, SkillSet
from .utils import evaluate_skillset_readiness, is_admin_user


def _get_skillset_display_context(skillset):
    standard = skillset.related_standards.select_related("domain__grade").prefetch_related("lessons").first()
    lesson_title = ""
    if standard:
        first_lesson = standard.lessons.order_by("id").first()
        lesson_title = (first_lesson.title or "").strip() if first_lesson else ""

    display_title = lesson_title or (standard.description.strip() if standard and standard.description else "") or skillset.title
    display_meta = []
    if standard:
        display_meta.append(standard.code)
        if standard.domain_id:
            display_meta.append(str(standard.domain.grade))
            display_meta.append(standard.domain.name)
    else:
        display_meta.append(skillset.title)

    return {
        "practice_display_title": display_title,
        "practice_display_meta": " | ".join(display_meta),
    }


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

    if request.GET.get("reset") == "1":
        Attempt.objects.filter(
            user=request.user,
            question__skill_set=skillset,
        ).delete()

    mastered_ids = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
        is_correct=True,
    ).values_list("question_id", flat=True)

    q = (
        PracticeQuestion.objects.filter(skill_set=skillset)
        .exclude(id__in=mastered_ids)
        .order_by("order", "id")
        .first()
    )

    if q:
        return redirect("practice:question", skillset_id=skillset.id, q_id=q.id)

    total = PracticeQuestion.objects.filter(skill_set=skillset).count()
    correct = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
        is_correct=True,
    ).values("question_id").distinct().count()

    from .models import UserSkillProgress

    UserSkillProgress.objects.update_or_create(
        user=request.user,
        skill_set=skillset,
        defaults={"is_mastered": total > 0 and correct == total},
    )

    return render(request, "practice/completed.html", {
        "skillset": skillset,
        "total_questions": total,
        "correct_questions": correct,
        "score_percent": int((correct / total) * 100) if total else 0,
        **_get_skillset_display_context(skillset),
    })


@login_required
def question_view(request, skillset_id, q_id):
    skillset = get_object_or_404(SkillSet, pk=skillset_id)
    question = get_object_or_404(PracticeQuestion, pk=q_id, skill_set=skillset)
    questions = list(
        PracticeQuestion.objects.filter(skill_set=skillset).order_by("order", "id")
    )
    current_index = next((i for i, item in enumerate(questions) if item.id == question.id), -1)
    question_number = current_index + 1 if current_index >= 0 else 1
    is_last_question = current_index == (len(questions) - 1)
    mastered_ids = list(
        Attempt.objects.filter(
            user=request.user,
            question__skill_set=skillset,
            is_correct=True,
        ).values_list("question_id", flat=True)
    )

    total = len(questions)
    correct = len(set(mastered_ids))
    remaining = total - correct
    display_context = _get_skillset_display_context(skillset)
    base_context = {
        "skillset": skillset,
        "question": question,
        "progress": {"total": total, "correct": correct, "remaining": remaining},
        "questions": questions,
        "mastered_ids": mastered_ids,
        "question_number": question_number,
        "is_last_question": is_last_question,
        **display_context,
    }

    if request.method == "POST":
        sel = request.POST.get("choice")
        if not sel:
            context = dict(base_context)
            context.update({
                "show_result": False,
                "feedback_type": "",
                "message": "Please select an answer before continuing.",
            })
            return render(request, "practice/question.html", context)

        is_correct = sel == question.correct_answer

        Attempt.objects.update_or_create(
            user=request.user,
            question=question,
            defaults={"selected": sel, "is_correct": is_correct},
        )

        refreshed_mastered_ids = list(
            Attempt.objects.filter(
                user=request.user,
                question__skill_set=skillset,
                is_correct=True,
            ).values_list("question_id", flat=True)
        )
        refreshed_correct = len(set(refreshed_mastered_ids))
        refreshed_remaining = total - refreshed_correct

        if not is_correct:
            context = dict(base_context)
            context.update({
                "selected": sel,
                "is_correct": False,
                "show_result": True,
                "feedback_type": "wrong",
                "message": "Try again until you get it right.",
                "mastered_ids": refreshed_mastered_ids,
                "progress": {
                    "total": total,
                    "correct": refreshed_correct,
                    "remaining": refreshed_remaining,
                },
            })
            return render(request, "practice/question.html", context)

        next_q = (
            PracticeQuestion.objects.filter(skill_set=skillset)
            .exclude(id__in=refreshed_mastered_ids)
            .order_by("order", "id")
            .first()
        )

        if not next_q:
            from .models import UserSkillProgress

            UserSkillProgress.objects.update_or_create(
                user=request.user,
                skill_set=skillset,
                defaults={"is_mastered": True},
            )
            next_url = redirect("practice:start", skillset_id=skillset.id).url
        else:
            next_url = redirect("practice:question", skillset_id=skillset.id, q_id=next_q.id).url

        context = dict(base_context)
        context.update({
            "selected": sel,
            "is_correct": True,
            "show_result": True,
            "feedback_type": "correct",
            "next_url": next_url,
            "mastered_ids": refreshed_mastered_ids,
            "progress": {
                "total": total,
                "correct": refreshed_correct,
                "remaining": refreshed_remaining,
            },
        })
        return render(request, "practice/question.html", context)

    return render(request, "practice/question.html", base_context)


class SkillSetReadinessView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, skillset_id):
        skillset = SkillSet.objects.get(pk=skillset_id)
        status = evaluate_skillset_readiness(request.user, skillset)

        html = render_to_string("practice/partials/readiness_result.html", {
            "status": status
        })
        return HttpResponse(html)
