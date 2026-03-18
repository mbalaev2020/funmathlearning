import json
import os
from datetime import datetime

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from assessments.models import Test, UserTest
from curriculum.models import Lesson
from practice.models import SkillSet, UserSkillProgress

from gamification.models import (
    Badge,
    GardenState,
    LoginStreak,
    Plant,
    UserGradeTreeAssignment,
    UserProgress,
)
from gamification.services import repair_tree_growth
from curriculum.models import UserLessonProgress


def _default_snapshot_path():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    return os.path.normpath(os.path.join(base_dir, "data", "test_user_snapshot.json"))


class Command(BaseCommand):
    help = "Sync the VPS test user to match the checked-in local completion snapshot."

    def add_arguments(self, parser):
        parser.add_argument(
            "--snapshot",
            default=_default_snapshot_path(),
            help="Path to the test user snapshot JSON file.",
        )

    def handle(self, *args, **options):
        snapshot_path = os.path.abspath(options["snapshot"])
        if not os.path.exists(snapshot_path):
            raise CommandError("Snapshot file not found: {0}".format(snapshot_path))

        with open(snapshot_path, "r", encoding="utf-8") as snapshot_file:
            snapshot = json.load(snapshot_file)

        user_payload = snapshot.get("user") or {}
        username = user_payload.get("username")
        if not username:
            raise CommandError("Snapshot is missing user.username")

        lesson_map = self._build_lesson_map(snapshot.get("lesson_progress", []))
        skill_map = self._build_skill_map(snapshot.get("skill_progress", []))
        test_map = self._build_test_map(snapshot.get("user_tests", []))

        with transaction.atomic():
            user = self._sync_user(user_payload)
            self._sync_tree_assignments(user, snapshot.get("tree_assignments", []))
            self._sync_lesson_progress(user, snapshot.get("lesson_progress", []), lesson_map)
            self._sync_skill_progress(user, snapshot.get("skill_progress", []), skill_map)
            self._sync_user_tests(user, snapshot.get("user_tests", []), test_map)
            self._sync_streak(user, snapshot.get("streak", {}))

            UserProgress.objects.filter(user=user).delete()
            Plant.objects.filter(user=user).delete()
            Badge.objects.filter(user=user).delete()
            GardenState.objects.filter(user=user).delete()

            repair_tree_growth(user)

        self.stdout.write(
            self.style.SUCCESS(
                "Synced test user '{0}' with {1} lessons, {2} skill rows, and {3} test rows.".format(
                    username,
                    len(snapshot.get("lesson_progress", [])),
                    len(snapshot.get("skill_progress", [])),
                    len(snapshot.get("user_tests", [])),
                )
            )
        )

    def _sync_user(self, payload):
        User = get_user_model()
        user, _ = User.objects.get_or_create(username=payload["username"])
        user.email = payload.get("email", "") or ""
        if hasattr(user, "role"):
            user.role = payload.get("role", "") or user.role
        if hasattr(user, "grade"):
            user.grade = payload.get("grade")
        user.is_active = bool(payload.get("is_active", True))
        user.is_staff = bool(payload.get("is_staff", False))
        user.is_superuser = bool(payload.get("is_superuser", False))
        user.save()
        return user

    def _sync_tree_assignments(self, user, assignments):
        UserGradeTreeAssignment.objects.filter(user=user).delete()
        rows = [
            UserGradeTreeAssignment(
                user=user,
                grade_level=item["grade_level"],
                tree_type=item["tree_type"],
            )
            for item in assignments
        ]
        if rows:
            UserGradeTreeAssignment.objects.bulk_create(rows)

    def _sync_lesson_progress(self, user, lesson_progress, lesson_map):
        UserLessonProgress.objects.filter(user=user).delete()
        rows = []
        for item in lesson_progress:
            lesson = lesson_map[(item["standard_code"], item["lesson_title"])]
            rows.append(UserLessonProgress(user=user, lesson=lesson))
        if rows:
            UserLessonProgress.objects.bulk_create(rows)

    def _sync_skill_progress(self, user, skill_progress, skill_map):
        UserSkillProgress.objects.filter(user=user).delete()
        rows = []
        for item in skill_progress:
            key = (item["title"], tuple(sorted(item.get("standard_codes", []))))
            rows.append(
                UserSkillProgress(
                    user=user,
                    skill_set=skill_map[key],
                    is_mastered=bool(item.get("is_mastered")),
                )
            )
        if rows:
            UserSkillProgress.objects.bulk_create(rows)

    def _sync_user_tests(self, user, user_tests, test_map):
        UserTest.objects.filter(user=user).delete()
        rows = []
        for item in user_tests:
            key = (
                item["title"],
                item.get("grade_level"),
                item["test_type"],
                tuple(sorted(item.get("standard_codes", []))),
            )
            rows.append(
                UserTest(
                    user=user,
                    test=test_map[key],
                    score=item.get("score"),
                    completed=bool(item.get("completed")),
                )
            )
        if rows:
            UserTest.objects.bulk_create(rows)

    def _sync_streak(self, user, streak_payload):
        streak, _ = LoginStreak.objects.get_or_create(user=user)
        streak.count = int(streak_payload.get("count", 0) or 0)
        last_login_day = streak_payload.get("last_login_day")
        if last_login_day:
            streak.last_login_day = datetime.strptime(last_login_day, "%Y-%m-%d").date()
        else:
            streak.last_login_day = None
        streak.save()

    def _build_lesson_map(self, lesson_progress):
        standard_codes = sorted({item["standard_code"] for item in lesson_progress})
        lessons = Lesson.objects.filter(standard__code__in=standard_codes).select_related("standard")
        lesson_map = {}
        duplicates = set()
        for lesson in lessons:
            key = (lesson.standard.code, lesson.title)
            if key in lesson_map:
                duplicates.add(key)
            lesson_map[key] = lesson
        if duplicates:
            raise CommandError(
                "Duplicate lesson identifiers found: {0}".format(
                    ", ".join("{0} / {1}".format(code, title) for code, title in sorted(duplicates))
                )
            )
        missing = [
            "{0} / {1}".format(item["standard_code"], item["lesson_title"])
            for item in lesson_progress
            if (item["standard_code"], item["lesson_title"]) not in lesson_map
        ]
        if missing:
            raise CommandError("Missing lessons for snapshot: {0}".format(", ".join(missing[:10])))
        return lesson_map

    def _build_skill_map(self, skill_progress):
        titles = sorted({item["title"] for item in skill_progress})
        skillsets = SkillSet.objects.filter(title__in=titles).prefetch_related("related_standards")
        skill_map = {}
        duplicates = set()
        for skillset in skillsets:
            key = (
                skillset.title,
                tuple(sorted(skillset.related_standards.order_by("code").values_list("code", flat=True))),
            )
            if key in skill_map:
                duplicates.add(key)
            skill_map[key] = skillset
        if duplicates:
            raise CommandError(
                "Duplicate skill set identifiers found: {0}".format(
                    ", ".join(
                        "{0} / {1}".format(title, ",".join(standard_codes))
                        for title, standard_codes in sorted(duplicates)
                    )
                )
            )
        missing = []
        for item in skill_progress:
            key = (item["title"], tuple(sorted(item.get("standard_codes", []))))
            if key not in skill_map:
                missing.append(
                    "{0} / {1}".format(item["title"], ",".join(key[1]))
                )
        if missing:
            raise CommandError("Missing skill sets for snapshot: {0}".format(", ".join(missing[:10])))
        return skill_map

    def _build_test_map(self, user_tests):
        titles = sorted({item["title"] for item in user_tests})
        tests = Test.objects.filter(title__in=titles).select_related("grade").prefetch_related("standards")
        test_map = {}
        duplicates = set()
        for test in tests:
            key = (
                test.title,
                test.grade.level if test.grade_id else None,
                test.test_type,
                tuple(sorted(test.standards.order_by("code").values_list("code", flat=True))),
            )
            if key in test_map:
                duplicates.add(key)
            test_map[key] = test
        if duplicates:
            raise CommandError(
                "Duplicate test identifiers found: {0}".format(
                    ", ".join(
                        "{0} / {1} / {2} / {3}".format(title, grade, test_type, ",".join(standard_codes))
                        for title, grade, test_type, standard_codes in sorted(duplicates)
                    )
                )
            )
        missing = [
            "{0} / {1} / {2} / {3}".format(
                item["title"],
                item.get("grade_level"),
                item["test_type"],
                ",".join(sorted(item.get("standard_codes", []))),
            )
            for item in user_tests
            if (
                item["title"],
                item.get("grade_level"),
                item["test_type"],
                tuple(sorted(item.get("standard_codes", []))),
            ) not in test_map
        ]
        if missing:
            raise CommandError("Missing tests for snapshot: {0}".format(", ".join(missing[:10])))
        return test_map
