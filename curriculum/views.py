from pathlib import Path

from django.db.models import Max
from django.shortcuts import get_object_or_404, render
from django.views.generic import ListView, DetailView

from .models import Grade, Domain, Standard, Lesson, UserLessonProgress
from practice.models import SkillSet, Attempt
from assessments.models import Test
from practice.utils import evaluate_test_readiness, has_mastered_standard, is_admin_user


VIDEO_EXTENSIONS = {".mp4", ".webm", ".ogg", ".mov", ".m4v"}


class GradeListView(ListView):
    model = Grade
    template_name = "curriculum/grade_list.html"
    context_object_name = "grades"


class DomainListView(ListView):
    template_name = "curriculum/domain_list.html"
    context_object_name = "domains"

    def get_queryset(self):
        self.grade = get_object_or_404(Grade, level=self.kwargs["grade_level"])
        return self.grade.domains.order_by("sort_order")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["grade"] = self.grade
        return ctx


class StandardListView(ListView):
    template_name = "curriculum/standard_list.html"
    context_object_name = "standards"

    def get_queryset(self):
        self.domain = get_object_or_404(
            Domain,
            grade__level=self.kwargs["grade_level"],
            slug=self.kwargs["domain_slug"],
        )
        return self.domain.standards.all()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["domain"] = self.domain
        ctx["grade"] = self.domain.grade
        return ctx


class StandardDetailView(DetailView):
    model = Standard
    template_name = "curriculum/standard_detail.html"
    context_object_name = "standard"

    def get_object(self):
        return get_object_or_404(
            Standard,
            pk=self.kwargs["pk"],
            domain__grade__level=self.kwargs["grade_level"],
            domain__slug=self.kwargs["domain_slug"],
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        admin_override = is_admin_user(user)
        last_activity_at = None

        lessons = list(self.object.lessons.all().order_by("id"))

        lesson_blocks = []
        for lesson in lessons:
            media_url = lesson.attachment.url if lesson.attachment else None
            media_suffix = Path(lesson.attachment.name).suffix.lower() if lesson.attachment else ""
            lesson_blocks.append({
                "lesson": lesson,
                "media_url": media_url,
                "is_video": media_suffix in VIDEO_EXTENSIONS,
            })

        skillsets = list(
            SkillSet.objects.filter(related_standards=self.object)
            .prefetch_related("practice_questions")
            .distinct()
        )

        answered_counts = {}
        if admin_override:
            answered_counts = {
                skillset.id: skillset.practice_questions.count()
                for skillset in skillsets
            }
        elif user.is_authenticated and skillsets:
            answered_rows = (
                Attempt.objects.filter(user=user, question__skill_set__in=skillsets)
                .values("question__skill_set")
                .distinct()
            )
            for row in answered_rows:
                skillset_id = row["question__skill_set"]
                answered_counts[skillset_id] = answered_counts.get(skillset_id, 0) + 1

        practice_sections = []
        total_practice_questions = 0
        answered_practice_questions = 0
        for skillset in skillsets:
            questions = list(skillset.practice_questions.all().order_by("order", "id"))
            total_questions = len(questions)
            answered_questions = answered_counts.get(skillset.id, 0)
            completed = total_questions > 0 and answered_questions >= total_questions

            total_practice_questions += total_questions
            answered_practice_questions += min(answered_questions, total_questions)

            practice_sections.append({
                "skillset": skillset,
                "questions": questions,
                "total_questions": total_questions,
                "answered_questions": answered_questions,
                "completed": completed,
            })

        tests = list(Test.objects.filter(standards=self.object).order_by("title").distinct())
        test_rows = []
        for test in tests:
            test_unlocked = bool(admin_override and test)
            if user.is_authenticated and test and not admin_override:
                test_unlocked = evaluate_test_readiness(user, test) == "ready"
            test_rows.append({
                "test": test,
                "unlocked": test_unlocked,
            })

        if user.is_authenticated:
            candidate_timestamps = []

            lesson_progress_time = (
                UserLessonProgress.objects.filter(user=user, lesson__standard=self.object)
                .aggregate(latest=Max("completed_at"))
                .get("latest")
            )
            if lesson_progress_time:
                candidate_timestamps.append(lesson_progress_time)

            if skillsets:
                practice_attempt_time = (
                    Attempt.objects.filter(user=user, question__skill_set__in=skillsets)
                    .aggregate(latest=Max("created_at"))
                    .get("latest")
                )
                if practice_attempt_time:
                    candidate_timestamps.append(practice_attempt_time)

            if tests:
                for test in tests:
                    user_test_time = (
                        test.usertest_set.filter(user=user)
                        .aggregate(latest_finished=Max("finished_at"), latest_started=Max("started_at"))
                    )
                    if user_test_time.get("latest_finished"):
                        candidate_timestamps.append(user_test_time["latest_finished"])
                    if user_test_time.get("latest_started"):
                        candidate_timestamps.append(user_test_time["latest_started"])

            if candidate_timestamps:
                last_activity_at = max(candidate_timestamps)

        ctx.update({
            "lessons": lessons,
            "lesson_blocks": lesson_blocks,
            "skillsets": skillsets,
            "practice_sections": practice_sections,
            "total_practice_questions": total_practice_questions,
            "answered_practice_questions": answered_practice_questions,
            "tests": tests,
            "test_rows": test_rows,
            "last_activity_at": last_activity_at,
        })
        return ctx


class LessonDetailView(DetailView):
    model = Lesson
    template_name = "curriculum/lesson_detail.html"
    context_object_name = "lesson"

    def get_object(self):
        lesson = get_object_or_404(
            Lesson,
            pk=self.kwargs["pk"],
            standard__domain__grade__level=self.kwargs["grade_level"],
            standard__domain__slug=self.kwargs["domain_slug"],
        )
        user = self.request.user
        if user.is_authenticated and not is_admin_user(user):
            UserLessonProgress.objects.update_or_create(
                user=user,
                lesson=lesson,
            )
        return lesson
