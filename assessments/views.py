from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from gamification.serializers import TestProgressSerializer
from practice.models import SkillSet
from practice.utils import has_mastered_standard, is_admin_user, is_skillset_completed

from .models import Question, Test, UserAnswer, UserTest


def _get_test_display_context(test):
    standard = test.standards.select_related("domain__grade").prefetch_related("lessons").first()
    lesson_title = ""
    if standard:
        first_lesson = standard.lessons.order_by("id").first()
        lesson_title = (first_lesson.title or "").strip() if first_lesson else ""

    display_title = lesson_title or (standard.description.strip() if standard and standard.description else "") or test.title
    display_meta = []
    if standard:
        display_meta.append(standard.code)
        if standard.domain_id:
            display_meta.append(str(standard.domain.grade))
            display_meta.append(standard.domain.name)
    else:
        display_meta.append(test.get_test_type_display())

    return {
        "test_display_title": display_title,
        "test_display_meta": " | ".join(display_meta),
    }


@login_required
def test_list(request):
    tests = Test.objects.select_related("grade").order_by("grade__level", "title")
    grouped_tests = {}
    ungraded_key = "Other Tests"
    admin_override = is_admin_user(request.user)

    for test in tests:
        progress = TestProgressSerializer(test, context={"request": request}).data
        raw_skillsets = progress.get("skillsets", [])

        unique_skillsets = {}
        for skillset_data in raw_skillsets:
            sid = skillset_data.get("id")
            if sid and sid not in unique_skillsets:
                unique_skillsets[sid] = {
                    "id": sid,
                    "title": skillset_data.get("title", ""),
                    "completed": False,
                }

        skillset_map = SkillSet.objects.in_bulk(unique_skillsets.keys())
        for sid in unique_skillsets:
            skillset = skillset_map.get(sid)
            unique_skillsets[sid]["completed"] = bool(
                admin_override or (skillset and is_skillset_completed(request.user, skillset))
            )

        skillsets = list(unique_skillsets.values())
        progress["skillsets"] = skillsets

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

    if not getattr(settings, "UNLOCK_ALL_TESTS", False):
        for standard in test.standards.all():
            if not has_mastered_standard(request.user, standard):
                progress = TestProgressSerializer(test, context={"request": request}).data
                return render(request, "assessments/locked.html", {
                    "test": test,
                    "standard": standard,
                    "message": "This test is locked. Complete all lessons and master all related practice skill sets first.",
                    "progress": progress,
                })

    if request.GET.get("reset") == "1" or restart:
        UserTest.objects.filter(user=request.user, test=test).delete()

    ut, _ = UserTest.objects.get_or_create(user=request.user, test=test)
    if ut.completed:
        return redirect("assessments:summary", ut.id)

    answered = ut.answers.values_list("question_id", flat=True)
    q = test.questions.exclude(id__in=answered).order_by("id").first()
    if q:
        return redirect("assessments:question", ut.id, q.id)

    total = test.questions.count()
    if total == 0:
        return render(request, "assessments/locked.html", {
            "test": test,
            "standard": test.standards.first(),
            "message": "This test has no questions yet.",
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
    if ut.completed:
        return redirect("assessments:summary", ut.id)

    question = get_object_or_404(Question, pk=q_id, test=ut.test)
    questions = list(ut.test.questions.order_by("id"))
    current_index = next((i for i, item in enumerate(questions) if item.id == question.id), -1)
    question_number = current_index + 1 if current_index >= 0 else 1
    is_last_question = current_index == (len(questions) - 1)
    display_context = _get_test_display_context(ut.test)

    if request.method == "POST":
        sel = request.POST.get("choice")
        if sel not in {"A", "B", "C", "D"}:
            answered_ids = list(
                UserAnswer.objects.filter(user_test=ut).values_list("question_id", flat=True)
            )
            return render(request, "assessments/question.html", {
                "question": question,
                "ut": ut,
                "choices": [
                    ("A", question.choice_a),
                    ("B", question.choice_b),
                    ("C", question.choice_c),
                    ("D", question.choice_d),
                ],
                "questions": questions,
                "answered_ids": answered_ids,
                "message": "Please select an answer before continuing.",
                "question_number": question_number,
                "is_last_question": is_last_question,
                **display_context,
            })

        is_correct = sel == question.correct_answer
        UserAnswer.objects.update_or_create(
            user_test=ut,
            question=question,
            defaults={"selected": sel, "is_correct": is_correct},
        )

        answered = ut.answers.values_list("question_id", flat=True)
        next_q = ut.test.questions.exclude(id__in=answered).order_by("id").first()
        if next_q:
            request.session["feedback"] = "correct" if is_correct else "wrong"
            request.session["feedback_explanation"] = question.explanation if not is_correct else ""
            return redirect("assessments:question", ut.id, next_q.id)

        total = ut.test.questions.count()
        ut.score = int((ut.answers.filter(is_correct=True).count() / total) * 100) if total else 0
        ut.completed = True
        ut.finished_at = timezone.now()
        ut.save(update_fields=["score", "completed", "finished_at"])
        return redirect("assessments:summary", ut.id)

    feedback = None
    feedback_type = None
    feedback_from_session = request.session.pop("feedback", None)
    if feedback_from_session == "correct":
        feedback = "Great job!"
        feedback_type = "correct"
    elif feedback_from_session == "wrong":
        feedback = "Incorrect Answer"
        feedback_type = "wrong"

    answered_ids = list(
        UserAnswer.objects.filter(user_test=ut).values_list("question_id", flat=True)
    )

    if question.id in answered_ids:
        next_q = ut.test.questions.exclude(id__in=answered_ids).order_by("id").first()
        if next_q:
            return redirect("assessments:question", ut.id, next_q.id)

        total = ut.test.questions.count()
        ut.score = int((ut.answers.filter(is_correct=True).count() / total) * 100) if total else 0
        ut.completed = True
        ut.finished_at = timezone.now()
        ut.save(update_fields=["score", "completed", "finished_at"])
        return redirect("assessments:summary", ut.id)

    return render(request, "assessments/question.html", {
        "question": question,
        "ut": ut,
        "choices": [
            ("A", question.choice_a),
            ("B", question.choice_b),
            ("C", question.choice_c),
            ("D", question.choice_d),
        ],
        "questions": questions,
        "answered_ids": answered_ids,
        "feedback": feedback,
        "feedback_type": feedback_type,
        "explanation": request.session.pop("feedback_explanation", ""),
        "question_number": question_number,
        "is_last_question": is_last_question,
        **display_context,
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
