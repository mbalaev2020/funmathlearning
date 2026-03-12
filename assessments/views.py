from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Test, Question, UserTest, UserAnswer
from practice.models import SkillSet
from practice.utils import has_mastered_standard, is_skillset_completed, is_admin_user
from gamification.serializers import TestProgressSerializer

@login_required
def test_list(request):
    tests = Test.objects.select_related("grade").order_by("grade__level", "title")
    grouped_tests = {}
    ungraded_key = "Other Tests"
    admin_override = is_admin_user(request.user)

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

        skillset_map = SkillSet.objects.in_bulk(unique_skillsets.keys())
        for sid in unique_skillsets:
            skillset = skillset_map.get(sid)
            unique_skillsets[sid]["completed"] = bool(
                admin_override or (skillset and is_skillset_completed(request.user, skillset))
            )

        skillsets = list(unique_skillsets.values())
        progress["skillsets"] = skillsets

        # Test progress should be based on answered test questions.
        total_questions = test.questions.count()
        user_test = None if admin_override else UserTest.objects.filter(user=request.user, test=test).first()
        answered_questions = total_questions if admin_override else (
            user_test.answers.values("question_id").distinct().count()
            if user_test else 0
        )
        correct_questions = total_questions if admin_override else (
            user_test.answers.filter(is_correct=True).values("question_id").distinct().count()
            if user_test else 0
        )
        completion_percent = int((answered_questions / total_questions) * 100) if total_questions else 0
        if admin_override:
            progress["unlocked"] = True

        key = str(test.grade) if test.grade else ungraded_key
        grouped_tests.setdefault(key, []).append({
            "test": test,
            "progress": progress,
            "total_skillsets": total_questions,
            "completed_skillsets": answered_questions,
            "correct_questions": correct_questions,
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
    restart = request.GET.get("restart") == "1"

    if not test.is_unlocked_for(request.user):
        progress = TestProgressSerializer(test, context={"request": request}).data
        standards = list(test.standards.all())
        blocked_standard = standards[0] if standards else None

        message = "This test is locked. Complete all lessons and master all related practice skill sets first."
        if not standards:
            message = "This test is locked because it has no linked standards yet."

        return render(request, "assessments/locked.html", {
            "test": test,
            "standard": blocked_standard,
            "message": message,
            "progress": progress,
        })

    # Check all related standards are mastered
    for standard in test.standards.all():
        if not has_mastered_standard(request.user, standard):
            # Include progress info for visual tracker
            progress = TestProgressSerializer(test, context={"request": request}).data

            return render(request, "assessments/locked.html", {
                "test": test,
                "standard": standard,  # Just show the first blocked one
                "message": "This test is locked. Complete all lessons and master all related practice skill sets first.",
                "progress": progress  # Send progress to template
            })

    if restart:
        UserTest.objects.filter(user=request.user, test=test).delete()

    # Test already completed
    ut, _ = UserTest.objects.get_or_create(user=request.user, test=test)
    if ut.completed:
        return redirect("assessments:summary", ut.id)

    # Serve next unanswered question
    answered = ut.answers.values_list("question_id", flat=True)
    q = test.questions.exclude(id__in=answered).order_by("id").first()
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
        if sel not in {"A", "B", "C", "D"}:
            return render(request, "assessments/question.html", {
                "question": q,
                "ut": ut,
                "choices": [
                    ('A', q.choice_a),
                    ('B', q.choice_b),
                    ('C', q.choice_c),
                    ('D', q.choice_d)
                ],
                "message": "Please select an answer before continuing.",
            })

        UserAnswer.objects.update_or_create(
            user_test=ut, question=q,
            defaults={"selected": sel, "is_correct": sel == q.correct_answer},
        )

        # Always advance after submit (correct or wrong) to the next unanswered question.
        answered = ut.answers.values_list("question_id", flat=True)
        next_q = ut.test.questions.exclude(id__in=answered).order_by("id").first()
        if next_q:
            return redirect("assessments:question", ut.id, next_q.id)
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
    total_questions = ut.test.questions.count()
    correct_questions = ut.answers.filter(is_correct=True).count()
    return render(request, "assessments/summary.html", {
        "ut": ut,
        "answers": ut.answers.select_related("question"),
        "total_questions": total_questions,
        "correct_questions": correct_questions,
    })


@login_required
def printable_test_view(request, test_id):
    test = get_object_or_404(Test.objects.prefetch_related("questions"), pk=test_id)
    questions = list(test.questions.order_by("id"))
    return render(request, "assessments/printable_test.html", {
        "test": test,
        "questions": questions,
    })
