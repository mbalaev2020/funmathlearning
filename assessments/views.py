from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Test, Question, UserTest, UserAnswer
from practice.models import UserSkillProgress
from practice.utils import has_mastered_standard
from gamification.serializers import TestProgressSerializer

@login_required
def test_list(request):
    tests = Test.objects.select_related("grade").order_by("grade__level", "title")
    grouped_tests = {}
    ungraded_key = "Other Tests"

    for test in tests:
        progress = TestProgressSerializer(test, context={"request": request}).data
        raw_skillsets = progress.get("skillsets", [])

        # Use distinct skillsets and real mastery records for progress on this page.
        # This avoids "always complete" behavior for admin users in serializer shortcuts.
        unique_skillsets = {}
        for s in raw_skillsets:
            sid = s.get("id")
            if sid and sid not in unique_skillsets:
                unique_skillsets[sid] = {"id": sid, "title": s.get("title", ""), "completed": False}

        skillset_ids = list(unique_skillsets.keys())
        mastered_ids = set(
            UserSkillProgress.objects.filter(
                user=request.user,
                skill_set_id__in=skillset_ids,
                is_mastered=True,
            ).values_list("skill_set_id", flat=True)
        )

        for sid in unique_skillsets:
            unique_skillsets[sid]["completed"] = sid in mastered_ids

        skillsets = list(unique_skillsets.values())
        progress["skillsets"] = skillsets

        # Test progress should be based on answered test questions.
        total_questions = test.questions.count()
        user_test = UserTest.objects.filter(user=request.user, test=test).first()
        answered_questions = (
            user_test.answers.values("question_id").distinct().count()
            if user_test else 0
        )
        completion_percent = int((answered_questions / total_questions) * 100) if total_questions else 0

        key = str(test.grade) if test.grade else ungraded_key
        grouped_tests.setdefault(key, []).append({
            "test": test,
            "progress": progress,
            "total_skillsets": total_questions,
            "completed_skillsets": answered_questions,
            "completion_percent": completion_percent,
        })

    grade_sections = [
        {"title": title, "items": items}
        for title, items in grouped_tests.items()
    ]

    return render(request, "assessments/test_list.html", {
        "grade_sections": grade_sections,
    })

@login_required
def test_start(request, test_id):
    test = get_object_or_404(Test, pk=test_id)

    # Check all related standards are mastered
    for standard in test.standards.all():
        if not has_mastered_standard(request.user, standard):
            # Include progress info for visual tracker
            progress = TestProgressSerializer(test, context={"request": request}).data

            return render(request, "assessments/locked.html", {
                "test": test,
                "standard": standard,  # Just show the first blocked one
                "message": "This test is locked. You must complete all related skills first.",
                "progress": progress  # Send progress to template
            })

    # Test already completed
    ut, _ = UserTest.objects.get_or_create(user=request.user, test=test)
    if ut.completed:
        return redirect("assessments:summary", ut.id)

    # Serve next unanswered question
    answered = ut.answers.values_list("question_id", flat=True)
    q = test.questions.exclude(id__in=answered).first()
    if q:
        return redirect("assessments:question", ut.id, q.id)

    # If all answered, calculate score and finish test
    total = test.questions.count()
    if total == 0:
        return render(request, "assessments/locked.html", {
            "test": test,
            "standard": test.standards.first(),
            "message": "This test has no questions yet."
        })

    correct = ut.answers.filter(is_correct=True).count()
    ut.score = int(correct / total * 100)
    ut.completed = True
    ut.finished_at = timezone.now()
    ut.save()

    return redirect("assessments:summary", ut.id)

@login_required
def question_view(request, ut_id, q_id):
    ut = get_object_or_404(UserTest, pk=ut_id, user=request.user)
    q = get_object_or_404(Question, pk=q_id, test=ut.test)

    if request.method == "POST":
        sel = request.POST.get("choice")
        UserAnswer.objects.update_or_create(
            user_test=ut, question=q,
            defaults={"selected": sel, "is_correct": sel == q.correct_answer},
        )
        return redirect("assessments:start", ut.test.id)

    return render(request, "assessments/question.html", {
        "question": q, 
        "ut": ut,
        "choices": [ #Fixing the choices as we get an error in the html loop
            ('A', q.choice_a),
            ('B', q.choice_b),
            ('C', q.choice_c),
            ('D', q.choice_d)
        ],
    })

@login_required
def summary_view(request, ut_id):
    ut = get_object_or_404(UserTest, pk=ut_id, user=request.user)
    return render(request, "assessments/summary.html", {"ut": ut, "answers": ut.answers.select_related("question")})
