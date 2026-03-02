from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.http import JsonResponse, HttpResponse
from django.template.loader import render_to_string

from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from .utils import evaluate_skillset_readiness
from .models import SkillSet, PracticeQuestion, Attempt


def skillset_list(request):
    return render(request, "practice/skillset_list.html", {"skillsets": SkillSet.objects.all()})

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

    q = PracticeQuestion.objects.filter(
        skill_set=skillset
    ).exclude(id__in=answered).first()

    if q:
        return redirect("practice:question", skillset_id=skillset.id, q_id=q.id)

    total = PracticeQuestion.objects.filter(skill_set=skillset).count()
    correct = Attempt.objects.filter(
        user=request.user,
        question__skill_set=skillset,
        is_correct=True
    ).values("question_id").distinct().count()

    from .models import UserSkillProgress
    UserSkillProgress.objects.update_or_create(
        user=request.user,
        skill_set=skillset,
        defaults={"is_mastered": total > 0 and correct == total}
    )

    return render(request, "practice/completed.html", {"skillset": skillset})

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

        # Always continue to next unanswered question.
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
