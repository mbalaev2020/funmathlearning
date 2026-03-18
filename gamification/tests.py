import json
import os
import tempfile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from assessments.models import Test, UserTest
from curriculum.models import Domain, Grade, Lesson, Standard, UserLessonProgress
from gamification.models import LoginStreak, UserGradeTreeAssignment
from gamification.services import TREE_ASSIGNMENT_GRADE_LEVELS, TREE_IDENTITY_BY_TYPE, get_tree_detail_payload
from practice.models import SkillSet, UserSkillProgress

User = get_user_model()


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class GamificationFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="student-garden",
            password="testpass123",
            role="student",
            grade=3,
            is_active=True,
        )
        self.admin_user = User.objects.create_user(
            username="admin-garden",
            password="testpass123",
            role="admin",
            grade=3,
            is_active=True,
        )
        self.client.force_login(self.user)
        self.grade = Grade.objects.create(level=3)
        self.domain = Domain.objects.create(grade=self.grade, name="Fractions", slug="fractions", sort_order=1)
        self.standard = Standard.objects.create(
            domain=self.domain,
            code="3.NF.1",
            description="Understand fractions as numbers.",
        )
        self.lesson = Lesson.objects.create(
            title="Fraction Lesson",
            content="Lesson content",
            standard=self.standard,
        )

    def test_dashboard_api_returns_grade_tree_first_payload_for_first_time_user(self):
        response = self.client.get(reverse("gamification:dashboard-data"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "success")
        data = payload["data"]
        self.assertNotIn("plants", data)
        self.assertEqual(data["streaks"]["current_streak"], 0)
        self.assertEqual(data["garden"]["health_score"], 0)
        self.assertEqual(len(data["grade_trees"]), 1)
        self.assertEqual(data["grade_trees"][0]["tree_stage"], "seed")
        self.assertEqual(data["grade_trees"][0]["stage_label"], "Seed")
        self.assertEqual(data["grade_trees"][0]["bloom_label"], "Resting")
        assignment = UserGradeTreeAssignment.objects.get(user=self.user, grade_level=3)
        self.assertEqual(data["grade_trees"][0]["tree_type"], assignment.tree_type)
        self.assertEqual(data["grade_trees"][0]["interactive_target"], "/gamification/tree/3/")
        self.assertEqual(len(data["progress_sections"]), 1)
        self.assertEqual(data["progress_sections"][0]["grade_label"], "Grade 3")

    def test_dashboard_api_returns_grade_tree_growth_from_completed_lessons(self):
        UserLessonProgress.objects.create(user=self.user, lesson=self.lesson)

        response = self.client.get(reverse("gamification:dashboard-data"))

        self.assertEqual(response.status_code, 200)
        tree = response.json()["data"]["grade_trees"][0]
        self.assertEqual(tree["completed_lessons"], 1)
        self.assertEqual(tree["total_lessons"], 1)
        self.assertEqual(tree["tree_stage"], "full_tree")
        self.assertEqual(tree["stage_label"], "Full Tree")
        self.assertEqual(tree["bloom_state"], "full_bloom")
        self.assertEqual(tree["bloom_label"], "Full Bloom")

    def test_dashboard_api_promotes_tree_to_young_tree_at_halfway_point(self):
        second_lesson = Lesson.objects.create(
            title="Second Fraction Lesson",
            content="More lesson content",
            standard=self.standard,
        )
        UserLessonProgress.objects.create(user=self.user, lesson=self.lesson)

        response = self.client.get(reverse("gamification:dashboard-data"))

        self.assertEqual(response.status_code, 200)
        tree = response.json()["data"]["grade_trees"][0]
        self.assertEqual(tree["completed_lessons"], 1)
        self.assertEqual(tree["total_lessons"], 2)
        self.assertEqual(tree["percent_complete"], 50.0)
        self.assertEqual(tree["tree_stage"], "young_tree")
        self.assertEqual(tree["stage_label"], "Young Tree")
        self.assertEqual(tree["stage_progress"], 0.0)

    def test_dashboard_api_includes_shsat_tree_when_grade_has_domains_but_no_lessons(self):
        shsat_grade = Grade.objects.create(level=10)
        Domain.objects.create(
            grade=shsat_grade,
            name="Number Sense",
            slug="number-sense",
            sort_order=1,
        )

        response = self.client.get(reverse("gamification:dashboard-data"))

        self.assertEqual(response.status_code, 200)
        grade_trees = response.json()["data"]["grade_trees"]
        shsat_tree = next((tree for tree in grade_trees if tree["grade_level"] == 10), None)
        self.assertIsNotNone(shsat_tree)
        self.assertEqual(shsat_tree["grade_label"], "SHSAT")
        assignment = UserGradeTreeAssignment.objects.get(user=self.user, grade_level=10)
        self.assertEqual(shsat_tree["tree_type"], assignment.tree_type)
        self.assertEqual(
            shsat_tree["tree_display_name"],
            TREE_IDENTITY_BY_TYPE[assignment.tree_type]["display_name"],
        )
        self.assertEqual(shsat_tree["total_lessons"], 0)
        self.assertEqual(shsat_tree["tree_stage"], "seed")

    def test_tree_detail_page_renders_for_selected_grade(self):
        response = self.client.get(reverse("gamification:tree-detail", args=[3]))
        payload = get_tree_detail_payload(self.user, 3)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, payload["grade_tree"]["tree_display_name"])
        self.assertContains(response, "Grade 3")
        self.assertContains(response, "Back to Learning Forest")
        self.assertContains(response, "Fractions")
        self.assertContains(response, "tree-detail-art")
        self.assertContains(response, "tree-detail-art-data")
        self.assertContains(response, "Fix Tree Growth")
        self.assertContains(response, "Click tree to expand")
        self.assertContains(response, "tree-art-modal")
        self.assertContains(response, "tree-art-zoom-fit")
        self.assertContains(response, "Drag to move. Use mouse wheel or the buttons to zoom.")
        self.assertNotContains(response, "Curriculum branches in this tree")
        self.assertNotContains(response, "Lesson Path")
        self.assertNotContains(response, "tree-hierarchy-host")
        self.assertNotContains(response, "Admin Growth Preview")
        self.assertNotContains(response, 'id="tree-growth-preview-slider"')

    def test_admin_tree_detail_page_shows_growth_preview_controls(self):
        self.client.force_login(self.admin_user)

        response = self.client.get(reverse("gamification:tree-detail", args=[3]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Growth Preview")
        self.assertContains(response, 'id="tree-growth-preview-slider"')
        self.assertContains(response, 'id="tree-growth-preview-number"')
        self.assertContains(response, 'id="tree-growth-preview-actual"')
        self.assertContains(response, "tree-stage-preview-config")

    def test_tree_detail_page_handles_empty_progress_state(self):
        response = self.client.get(reverse("gamification:tree-detail", args=[3]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Your tree is ready to begin growing.")

    def test_tree_detail_payload_includes_normalized_hierarchy(self):
        payload = get_tree_detail_payload(self.user, 3)

        self.assertIsNotNone(payload)
        hierarchy = payload["tree_hierarchy"]
        self.assertEqual(hierarchy["root_id"], "grade-3")
        self.assertEqual(hierarchy["depth_count"], 4)
        self.assertFalse(hierarchy["has_incomplete_structure"])
        self.assertTrue(any(node["node_type"] == "domain" and node["label"] == "Fractions" for node in hierarchy["nodes"]))
        self.assertTrue(any(node["node_type"] == "standard" and node["label"] == "3.NF.1" for node in hierarchy["nodes"]))
        self.assertTrue(any(node["node_type"] == "lesson" and node["label"] == "Fraction Lesson" for node in hierarchy["nodes"]))
        self.assertTrue(any(edge["from_node_id"] == "grade-3" and edge["to_node_id"] == "domain-fractions" for edge in hierarchy["edges"]))

    def test_tree_detail_payload_keeps_stable_order_for_multiple_branches(self):
        later_domain = Domain.objects.create(grade=self.grade, name="Geometry", slug="geometry", sort_order=2)
        later_standard = Standard.objects.create(
            domain=later_domain,
            code="3.G.1",
            description="Reason with shapes.",
        )
        Lesson.objects.create(
            title="Geometry Lesson",
            content="More content",
            standard=later_standard,
        )

        first_payload = get_tree_detail_payload(self.user, 3)
        second_payload = get_tree_detail_payload(self.user, 3)

        first_sort_keys = [node["sort_key"] for node in first_payload["tree_hierarchy"]["nodes"]]
        second_sort_keys = [node["sort_key"] for node in second_payload["tree_hierarchy"]["nodes"]]
        self.assertEqual(first_sort_keys, second_sort_keys)
        domain_labels = [
            node["label"]
            for node in first_payload["tree_hierarchy"]["nodes"]
            if node["node_type"] == "domain"
        ]
        self.assertEqual(domain_labels, ["Fractions", "Geometry"])

    def test_tree_detail_payload_marks_partial_hierarchy_for_empty_branch(self):
        Domain.objects.create(grade=self.grade, name="Expressions", slug="expressions", sort_order=2)

        payload = get_tree_detail_payload(self.user, 3)

        self.assertTrue(payload["tree_hierarchy"]["has_incomplete_structure"])
        self.assertIn("Some parts of this tree are still being mapped", payload["tree_hierarchy"]["fallback_message"])

    def test_tree_detail_payload_keeps_long_lesson_labels_in_hierarchy_data(self):
        self.lesson.title = "Fraction Lesson With A Very Long Label For Testing Tree Wrapping"
        self.lesson.save(update_fields=["title"])

        payload = get_tree_detail_payload(self.user, 3)

        self.assertTrue(
            any(
                node["label"] == "Fraction Lesson With A Very Long Label For Testing Tree Wrapping"
                for node in payload["tree_hierarchy"]["nodes"]
            )
        )

    def test_repair_tree_growth_view_redirects_back_to_tree_detail(self):
        response = self.client.post(reverse("gamification:repair-tree-growth", args=[3]), follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tree growth refreshed from lesson progress.")
        self.assertContains(response, "Fix Tree Growth")

    def test_new_user_gets_unique_tree_assignments_for_all_supported_grades(self):
        assignments = list(
            UserGradeTreeAssignment.objects.filter(user=self.user).order_by("grade_level")
        )

        self.assertEqual(
            [assignment.grade_level for assignment in assignments],
            list(TREE_ASSIGNMENT_GRADE_LEVELS),
        )
        self.assertEqual(len(assignments), len(TREE_ASSIGNMENT_GRADE_LEVELS))
        self.assertEqual(
            len({assignment.tree_type for assignment in assignments}),
            len(TREE_ASSIGNMENT_GRADE_LEVELS),
        )

    def test_tree_assignment_persists_for_user_across_payload_requests(self):
        grade_seven = Grade.objects.create(level=7)
        domain = Domain.objects.create(grade=grade_seven, name="Ratios", slug="ratios", sort_order=1)
        standard = Standard.objects.create(
            domain=domain,
            code="7.RP.1",
            description="Analyze proportional relationships.",
        )
        Lesson.objects.create(
            title="Ratio Lesson",
            content="Lesson content",
            standard=standard,
        )
        grade_seven_user = User.objects.create_user(
            username="student-grade-seven",
            password="testpass123",
            role="student",
            grade=7,
            is_active=True,
        )

        assignment = UserGradeTreeAssignment.objects.get(user=grade_seven_user, grade_level=7)
        first_payload = get_tree_detail_payload(grade_seven_user, 7)
        second_payload = get_tree_detail_payload(grade_seven_user, 7)

        self.assertIsNotNone(first_payload)
        self.assertIsNotNone(second_payload)
        self.assertEqual(first_payload["grade_tree"]["tree_type"], assignment.tree_type)
        self.assertEqual(second_payload["grade_tree"]["tree_type"], assignment.tree_type)
        self.assertEqual(
            first_payload["grade_tree"]["tree_display_name"],
            TREE_IDENTITY_BY_TYPE[assignment.tree_type]["display_name"],
        )
        self.assertEqual(
            second_payload["grade_tree"]["tree_display_name"],
            TREE_IDENTITY_BY_TYPE[assignment.tree_type]["display_name"],
        )

    def test_streak_endpoint_does_not_increment_twice_on_same_day(self):
        first = self.client.post(reverse("gamification:update-streak"))
        second = self.client.post(reverse("gamification:update-streak"))

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["data"]["current_streak"], 1)
        self.assertEqual(second.json()["data"]["current_streak"], 1)
        self.assertEqual(LoginStreak.objects.get(user=self.user).count, 1)

    def test_progress_update_rejects_invalid_category(self):
        response = self.client.post(
            reverse("gamification:update-progress"),
            {"category": "not-a-real-domain"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["status"], "error")

    def test_progress_update_reflects_mastered_skillsets_without_duplicate_credit(self):
        skillset = SkillSet.objects.create(title="Fractions Practice")
        skillset.related_standards.add(self.standard)
        UserSkillProgress.objects.create(user=self.user, skill_set=skillset, is_mastered=True)

        first = self.client.post(
            reverse("gamification:update-progress"),
            {"category": self.domain.slug},
            content_type="application/json",
        )
        second = self.client.post(
            reverse("gamification:update-progress"),
            {"category": self.domain.slug},
            content_type="application/json",
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.json()["data"]["updated_progress"]["percent_complete"], 100.0)
        self.assertEqual(second.json()["data"]["updated_progress"]["skills_mastered"], 1)
        self.assertEqual(first.json()["data"]["new_stage"], "bloomed")

    def test_dashboard_page_removes_old_plant_copy(self):
        response = self.client.get(reverse("gamification:gamification-page"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Your Plants")
        self.assertNotContains(response, "Test Readiness")
        self.assertNotContains(response, "Learning Path By Grade")
        self.assertNotContains(response, "Milestone Sections")
        self.assertNotContains(response, "Skill Set Readiness")
        self.assertContains(response, "Your Learning Forest")


class SyncTestUserSnapshotCommandTests(TestCase):
    def setUp(self):
        self.grade = Grade.objects.create(level=3)
        self.domain = Domain.objects.create(grade=self.grade, name="Fractions", slug="fractions", sort_order=1)
        self.standard = Standard.objects.create(
            domain=self.domain,
            code="3.NF.1",
            description="Understand fractions as numbers.",
        )
        self.lesson = Lesson.objects.create(
            title="Fraction Lesson",
            content="Lesson content",
            standard=self.standard,
        )
        self.skillset = SkillSet.objects.create(title="Fractions Practice")
        self.skillset.related_standards.add(self.standard)
        self.test = Test.objects.create(
            title="Grade 3 Fractions Test",
            test_type="sectional",
            grade=self.grade,
        )

    def test_sync_test_user_snapshot_command_applies_snapshot(self):
        snapshot = {
            "user": {
                "username": "test",
                "email": "test@example.com",
                "role": "student",
                "grade": 3,
                "is_active": True,
                "is_staff": False,
                "is_superuser": False,
            },
            "streak": {
                "count": 6,
                "last_login_day": "2026-03-18",
            },
            "tree_assignments": [
                {"grade_level": 3, "tree_type": "maple"},
                {"grade_level": 4, "tree_type": "oak"},
                {"grade_level": 5, "tree_type": "elm"},
                {"grade_level": 6, "tree_type": "birch"},
                {"grade_level": 7, "tree_type": "willow"},
                {"grade_level": 8, "tree_type": "blossom"},
                {"grade_level": 10, "tree_type": "shsat"},
                {"grade_level": 11, "tree_type": "jacaranda"},
            ],
            "lesson_progress": [
                {"standard_code": "3.NF.1", "lesson_title": "Fraction Lesson"},
            ],
            "skill_progress": [
                {"title": "Fractions Practice", "standard_codes": ["3.NF.1"], "is_mastered": True},
            ],
            "user_tests": [
                {
                    "title": "Grade 3 Fractions Test",
                    "grade_level": 3,
                    "test_type": "sectional",
                    "standard_codes": [],
                    "completed": True,
                    "score": 95,
                }
            ],
        }

        snapshot_file = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
        try:
            json.dump(snapshot, snapshot_file)
            snapshot_file.close()

            call_command("sync_test_user_snapshot", snapshot=snapshot_file.name)

            user = User.objects.get(username="test")
            self.assertEqual(user.email, "test@example.com")
            self.assertEqual(user.grade, 3)
            self.assertEqual(user.role, "student")
            self.assertTrue(user.is_active)
            self.assertEqual(UserLessonProgress.objects.filter(user=user).count(), 1)
            self.assertEqual(UserSkillProgress.objects.filter(user=user, is_mastered=True).count(), 1)
            self.assertEqual(UserTest.objects.filter(user=user, completed=True).count(), 1)
            self.assertEqual(LoginStreak.objects.get(user=user).count, 6)
            self.assertEqual(
                list(
                    UserGradeTreeAssignment.objects.filter(user=user)
                    .order_by("grade_level")
                    .values_list("grade_level", "tree_type")
                ),
                [
                    (3, "maple"),
                    (4, "oak"),
                    (5, "elm"),
                    (6, "birch"),
                    (7, "willow"),
                    (8, "blossom"),
                    (10, "shsat"),
                    (11, "jacaranda"),
                ],
            )
        finally:
            if os.path.exists(snapshot_file.name):
                os.unlink(snapshot_file.name)
