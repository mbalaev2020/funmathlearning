from django.contrib.auth.decorators import login_required
from django.db import OperationalError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from urllib.parse import urlencode

from curriculum.models import UserLessonProgress
from gamification.serializers import TestProgressSerializer
from practice.models import SkillSet
from practice.utils import evaluate_skillset_readiness, evaluate_test_readiness, is_admin_user, is_skillset_completed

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


def _build_section_rows(user, test, admin_override=False):
    section_rows = []
    standards = list(test.standards.select_related("domain__grade"))

    for standard in standards:
        lessons = list(standard.lessons.all())
        skillsets = list(
            SkillSet.objects.filter(related_standards=standard).order_by("title").distinct()
        )
        if not skillsets:
            continue

        completed_lesson_ids = set()
        if lessons and not admin_override:
            completed_lesson_ids = set(
                UserLessonProgress.objects.filter(user=user, lesson__in=lessons)
                .values_list("lesson_id", flat=True)
                .distinct()
            )

        lessons_complete = bool(lessons) and (
            admin_override or len(completed_lesson_ids) == len(lessons)
        )
        practice_complete = bool(skillsets) and (
            admin_override or all(
                is_skillset_completed(user, skillset)
                and evaluate_skillset_readiness(user, skillset) == "ready"
                for skillset in skillsets
            )
        )
        unlocked = lessons_complete and practice_complete
        if lessons_complete:
            action_url = reverse("practice:start", args=[skillsets[0].id])
            action_label = "Open Practice"
        else:
            action_url = reverse(
                "curriculum:standard_detail",
                args=[standard.domain.grade.level, standard.domain.slug, standard.id],
            )
            action_label = "Open Lessons"

        section_rows.append({
            "standard_id": standard.id,
            "code": standard.code,
            "title": standard.description.strip() or standard.code,
            "skillset_id": skillsets[0].id,
            "skillset_count": len(skillsets),
            "lessons_complete": lessons_complete,
            "practice_complete": practice_complete,
            "unlocked": unlocked,
            "action_url": action_url,
            "action_label": action_label,
        })

    return section_rows


@login_required
def test_list(request):
    tests = Test.objects.select_related("grade").order_by("grade__level", "title")
    grouped_tests = {}
    ungraded_key = "Other Tests"
    admin_override = is_admin_user(request.user)
    try:
        for test in tests:
            progress = TestProgressSerializer(test, context={"request": request}).data
            section_rows = _build_section_rows(request.user, test, admin_override=admin_override)
            if not section_rows:
                continue
            readiness = "ready" if admin_override else evaluate_test_readiness(request.user, test)

            total_questions = test.questions.count()
            user_test = None if admin_override else UserTest.objects.filter(user=request.user, test=test).first()
            answered_questions = total_questions if admin_override else (
                user_test.answers.values("question_id").distinct().count() if user_test else 0
            )
            correct_questions = total_questions if admin_override else (
                user_test.answers.filter(is_correct=True).values("question_id").distinct().count() if user_test else 0
            )
            completion_percent = int((answered_questions / total_questions) * 100) if total_questions else 0
            completed_sections = sum(1 for row in section_rows if row["unlocked"])
            total_sections = len(section_rows)
            is_locked = readiness != "ready"

            if admin_override:
                progress["unlocked"] = True
                progress["readiness"] = "ready"
            else:
                progress["unlocked"] = not is_locked
                progress["readiness"] = readiness

            key = str(test.grade) if test.grade else ungraded_key
            grouped_tests.setdefault(key, []).append({
                "test": test,
                "progress": progress,
                "section_rows": section_rows,
                "total_sections": total_sections,
                "total_skillsets": total_questions,
                "completed_sections": completed_sections,
                "answered_questions": answered_questions,
                "total_questions": total_questions,
                "correct_questions": correct_questions,
                "completion_percent": completion_percent,
                "is_locked": is_locked,
                "readiness": readiness,
            })
    except OperationalError:
        return render(
            request,
            "assessments/test_list.html",
            {
                "grade_sections": [],
                "db_error": True,
            },
            status=503,
        )

    grade_sections = [{"title": title, "items": items} for title, items in grouped_tests.items()]
    return render(request, "assessments/test_list.html", {"grade_sections": grade_sections})


@login_required
def test_start(request, test_id):
    test = get_object_or_404(Test, pk=test_id)
    restart = request.GET.get("restart") == "1"
    readiness = evaluate_test_readiness(request.user, test)

    if readiness != "ready":
        progress = TestProgressSerializer(test, context={"request": request}).data
        standards = list(test.standards.all())
        blocked_standard = standards[0] if standards else None

        message = "This test is locked. Complete all lessons and master all related practice skill sets first."
        if not standards:
            message = "This test is locked because it has no linked standards yet."
        elif readiness == "needs_review":
            message = "This test is locked. Finish and master the linked practice sections first."

        progress["unlocked"] = False
        progress["readiness"] = readiness

        return render(request, "assessments/locked.html", {
            "test": test,
            "standard": blocked_standard,
            "message": message,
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
    question = get_object_or_404(Question.objects.select_related("test"), pk=q_id)
    ut = UserTest.objects.filter(pk=ut_id, user=request.user, test=question.test).first()
    if not ut:
        return redirect("assessments:start", question.test.id)
    if ut.completed:
        return redirect("assessments:summary", ut.id)
    if question.test_id != ut.test_id:
        return redirect("assessments:start", ut.test.id)
    questions = list(ut.test.questions.order_by("id"))
    current_index = next((i for i, item in enumerate(questions) if item.id == question.id), -1)
    question_number = current_index + 1 if current_index >= 0 else 1
    is_last_question = current_index == (len(questions) - 1)
    display_context = _get_test_display_context(ut.test)

    if request.method == "POST":
        sel = request.POST.get("choice")
        if sel not in {"A", "B", "C", "D"}:
            answered_ids = list(UserAnswer.objects.filter(user_test=ut).values_list("question_id", flat=True))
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
            params = {"feedback": "correct" if is_correct else "wrong"}
            if not is_correct:
                params["from_q"] = question.id
            next_url = "{}?{}".format(
                redirect("assessments:question", ut.id, next_q.id).url,
                urlencode(params),
            )
            return redirect(next_url)
        return redirect("assessments:start", ut.test.id)

    feedback = None
    feedback_type = None
    explanation = ""
    feedback_param = request.GET.get("feedback")
    if feedback_param == "correct":
        feedback = "Great job!"
        feedback_type = "correct"
    elif feedback_param == "wrong":
        feedback = "Incorrect Answer"
        feedback_type = "wrong"
        from_q = request.GET.get("from_q")
        if from_q and from_q.isdigit():
            previous_question = ut.test.questions.filter(pk=int(from_q)).only("explanation").first()
            if previous_question:
                explanation = previous_question.explanation

    answered_ids = list(UserAnswer.objects.filter(user_test=ut).values_list("question_id", flat=True))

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
        "explanation": explanation,
        "question_number": question_number,
        "is_last_question": is_last_question,
        **display_context,
    })


@login_required
def summary_view(request, ut_id):
    ut = get_object_or_404(UserTest, pk=ut_id, user=request.user)
    total_questions = ut.test.questions.count()
    correct_questions = ut.answers.filter(is_correct=True).count()
    incorrect_questions = max(total_questions - correct_questions, 0)
    display_context = _get_test_display_context(ut.test)
    return render(request, "assessments/summary.html", {
        "ut": ut,
        "answers": ut.answers.select_related("question"),
        "total_questions": total_questions,
        "correct_questions": correct_questions,
        "incorrect_questions": incorrect_questions,
        **display_context,
    })


@login_required
def printable_test_view(request, test_id):
    test = get_object_or_404(Test.objects.prefetch_related("questions"), pk=test_id)
    questions = list(test.questions.order_by("id"))
    return render(request, "assessments/printable_test.html", {
        "test": test,
        "questions": questions,
    })
