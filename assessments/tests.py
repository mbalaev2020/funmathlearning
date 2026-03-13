from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import OperationalError
from django.test import TestCase, override_settings
from django.urls import reverse
from unittest.mock import patch

from curriculum.models import Domain, Grade, Lesson, Standard, UserLessonProgress
from practice.models import Attempt, PracticeQuestion, SkillSet, UserSkillProgress

from .models import Question, Test, UserTest


User = get_user_model()


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class AssessmentFlowTests(TestCase):
    def test_completed_test_keeps_user_logged_in_and_shows_summary(self):
        user = User.objects.create_user(
            username="admin1",
            password="testpass123",
            role="admin",
        )
        test = Test.objects.create(title="Fractions Check", test_type="review")
        question = Question.objects.create(
            test=test,
            text="What is 1/2 + 1/4?",
            choice_a="1/3",
            choice_b="3/4",
            choice_c="2/4",
            choice_d="1",
            correct_answer="B",
        )

        self.client.force_login(user)

        start_response = self.client.get(reverse("assessments:start", args=[test.id]))
        user_test = UserTest.objects.get(user=user, test=test)
        self.assertRedirects(
            start_response,
            reverse("assessments:question", args=[user_test.id, question.id]),
        )

        answer_response = self.client.post(
            reverse("assessments:question", args=[user_test.id, question.id]),
            {"choice": "B"},
        )
        self.assertRedirects(
            answer_response,
            reverse("assessments:start", args=[test.id]),
            fetch_redirect_response=False,
        )

        summary_redirect = self.client.get(reverse("assessments:start", args=[test.id]))
        user_test.refresh_from_db()
        self.assertTrue(user_test.completed)
        self.assertRedirects(
            summary_redirect,
            reverse("assessments:summary", args=[user_test.id]),
        )

        summary_response = self.client.get(reverse("assessments:summary", args=[user_test.id]))
        self.assertEqual(summary_response.status_code, 200)
        self.assertContains(summary_response, "Fractions Check")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.id)

    def test_completed_test_question_url_redirects_to_summary(self):
        user = User.objects.create_user(
            username="admin2",
            password="testpass123",
            role="admin",
        )
        test = Test.objects.create(title="Decimals Check", test_type="review")
        question = Question.objects.create(
            test=test,
            text="What is 0.5 + 0.25?",
            choice_a="0.75",
            choice_b="0.60",
            choice_c="0.80",
            choice_d="0.70",
            correct_answer="A",
        )
        user_test = UserTest.objects.create(user=user, test=test, score=100, completed=True)

        self.client.force_login(user)

        response = self.client.get(reverse("assessments:question", args=[user_test.id, question.id]))

        self.assertRedirects(response, reverse("assessments:summary", args=[user_test.id]))

    def test_stale_user_test_question_url_redirects_back_to_test_start(self):
        user = User.objects.create_user(
            username="admin-stale-ut",
            password="testpass123",
            role="admin",
        )
        test = Test.objects.create(title="Fractions Review", test_type="review")
        question = Question.objects.create(
            test=test,
            text="What is 3/4 of 8?",
            choice_a="4",
            choice_b="5",
            choice_c="6",
            choice_d="7",
            correct_answer="C",
        )

        self.client.force_login(user)

        response = self.client.get(reverse("assessments:question", args=[999999, question.id]))

        self.assertRedirects(
            response,
            reverse("assessments:start", args=[test.id]),
            fetch_redirect_response=False,
        )

    @override_settings(
        DEBUG=False,
        SITE_BASE_URL="https://funlearningmath.com",
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1", "funlearningmath.com"],
    )
    def test_answer_submission_keeps_localhost_session_with_long_feedback(self):
        user = User.objects.create_user(
            username="admin-local-answer",
            password="testpass123",
            role="admin",
        )
        test = Test.objects.create(title="Mixed Operations", test_type="review")
        first_question = Question.objects.create(
            test=test,
            text="What is 7 + 5?",
            choice_a="10",
            choice_b="11",
            choice_c="12",
            choice_d="13",
            correct_answer="C",
            explanation="Use place value. " * 400,
        )
        second_question = Question.objects.create(
            test=test,
            text="What is 9 - 3?",
            choice_a="6",
            choice_b="5",
            choice_c="4",
            choice_d="3",
            correct_answer="A",
        )

        self.client.force_login(user)

        start_response = self.client.get(
            reverse("assessments:start", args=[test.id]),
            HTTP_HOST="127.0.0.1:8000",
        )
        user_test = UserTest.objects.get(user=user, test=test)
        self.assertRedirects(
            start_response,
            reverse("assessments:question", args=[user_test.id, first_question.id]),
            fetch_redirect_response=False,
        )

        response = self.client.post(
            reverse("assessments:question", args=[user_test.id, first_question.id]),
            {"choice": "A"},
            HTTP_HOST="127.0.0.1:8000",
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, second_question.text)
        self.assertNotContains(response, "Log In")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.id)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class AssessmentAccessTests(TestCase):
    def setUp(self):
        self.grade = Grade.objects.create(level=3)
        self.domain = Domain.objects.create(grade=self.grade, name="Numbers", sort_order=1)
        self.standard = Standard.objects.create(
            domain=self.domain,
            code="3.01.01",
            description="Add and subtract within 1000",
        )
        self.test = Test.objects.create(
            title="3.01.01 Test",
            test_type="sectional",
            grade=self.grade,
        )
        self.test.standards.add(self.standard)
        Question.objects.create(
            test=self.test,
            text="What is 2 + 2?",
            choice_a="3",
            choice_b="4",
            choice_c="5",
            choice_d="6",
            correct_answer="B",
        )
        self.skillset = SkillSet.objects.create(title="Add within 10")
        self.skillset.related_standards.add(self.standard)

    def test_logged_in_student_can_open_test_start(self):
        user = User.objects.create_user(
            username="student-open",
            password="testpass123",
            role="student",
        )
        UserSkillProgress.objects.create(user=user, skill_set=self.skillset, is_mastered=True)
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:start", args=[self.test.id]))

        self.assertNotEqual(response.status_code, 301)
        self.assertNotEqual(response.status_code, 302)
        self.assertNotContains(response, "Log In")

    def test_anonymous_student_is_sent_to_login_with_next(self):
        response = self.client.get(reverse("assessments:start", args=[self.test.id]))

        self.assertIn(response.status_code, {301, 302})
        self.assertIn(settings.LOGIN_URL, response.url)
        self.assertIn(reverse("assessments:start", args=[self.test.id]), response.url)

    def test_test_list_marks_test_locked_when_lessons_and_practice_are_incomplete(self):
        user = User.objects.create_user(
            username="student-locked",
            password="testpass123",
            role="student",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:list"))

        item = response.context["grade_sections"][0]["items"][0]
        self.assertTrue(item["is_locked"])
        self.assertEqual(item["readiness"], "locked")
        self.assertEqual(item["completed_sections"], 0)
        self.assertEqual(item["total_sections"], 1)
        self.assertEqual(
            item["section_rows"][0]["action_url"],
            reverse("curriculum:standard_detail", args=[self.grade.level, self.domain.slug, self.standard.id]),
        )
        self.assertEqual(item["section_rows"][0]["action_label"], "Open Lessons")

    def test_test_list_hides_no_linked_sections_test(self):
        user = User.objects.create_user(
            username="student-no-sections",
            password="testpass123",
            role="student",
        )
        standalone_test = Test.objects.create(
            title="Fractions Check",
            test_type="review",
        )
        Question.objects.create(
            test=standalone_test,
            text="What is 1/2 + 1/2?",
            choice_a="1",
            choice_b="2",
            choice_c="1/2",
            choice_d="0",
            correct_answer="A",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:list"))

        self.assertNotContains(response, "Fractions Check")

    def test_test_list_marks_test_locked_when_practice_needs_review(self):
        user = User.objects.create_user(
            username="student-needs-review",
            password="testpass123",
            role="student",
        )
        lesson = Lesson.objects.create(
            title="Lesson 1",
            standard=self.standard,
            content="Practice before test",
        )
        UserLessonProgress.objects.create(user=user, lesson=lesson)
        practice_question = PracticeQuestion.objects.create(
            skill_set=self.skillset,
            question_text="1 + 1",
            choice_a="2",
            choice_b="3",
            choice_c="4",
            choice_d="5",
            correct_answer="A",
            order=1,
        )
        Attempt.objects.create(
            user=user,
            question=practice_question,
            selected="B",
            is_correct=False,
        )
        Attempt.objects.create(
            user=user,
            question=practice_question,
            selected="A",
            is_correct=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:list"))

        item = response.context["grade_sections"][0]["items"][0]
        self.assertTrue(item["is_locked"])
        self.assertEqual(item["readiness"], "needs_review")
        self.assertEqual(item["completed_sections"], 0)
        self.assertFalse(item["section_rows"][0]["practice_complete"])
        self.assertFalse(self.test.is_unlocked_for(user))

    def test_test_list_unlocks_test_only_after_lessons_and_practice_are_complete(self):
        user = User.objects.create_user(
            username="student-unlocked",
            password="testpass123",
            role="student",
        )
        lesson = Lesson.objects.create(
            title="Lesson Unlock",
            standard=self.standard,
            content="Finish lesson and practice",
        )
        UserLessonProgress.objects.create(user=user, lesson=lesson)
        practice_question = PracticeQuestion.objects.create(
            skill_set=self.skillset,
            question_text="3 + 3",
            choice_a="5",
            choice_b="6",
            choice_c="7",
            choice_d="8",
            correct_answer="B",
            order=1,
        )
        Attempt.objects.create(
            user=user,
            question=practice_question,
            selected="B",
            is_correct=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:list"))

        item = response.context["grade_sections"][0]["items"][0]
        self.assertFalse(item["is_locked"])
        self.assertEqual(item["completed_sections"], 1)
        self.assertTrue(item["section_rows"][0]["lessons_complete"])
        self.assertTrue(item["section_rows"][0]["practice_complete"])
        self.assertTrue(item["section_rows"][0]["unlocked"])
        self.assertEqual(
            item["section_rows"][0]["action_url"],
            reverse("practice:start", args=[self.skillset.id]),
        )
        self.assertEqual(item["section_rows"][0]["action_label"], "Open Practice")

    def test_opening_standard_page_does_not_auto_complete_lessons(self):
        user = User.objects.create_user(
            username="student-no-auto-unlock",
            password="testpass123",
            role="student",
        )
        Lesson.objects.create(
            title="Lesson Manual",
            standard=self.standard,
            content="This should require actual completion",
        )
        self.client.force_login(user)

        self.client.get(
            reverse("curriculum:standard_detail", args=[self.grade.level, self.domain.slug, self.standard.id])
        )
        response = self.client.get(reverse("assessments:list"))

        item = response.context["grade_sections"][0]["items"][0]
        self.assertTrue(item["is_locked"])
        self.assertFalse(item["section_rows"][0]["lessons_complete"])

    @patch("assessments.views._build_section_rows", side_effect=OperationalError("disk I/O error"))
    def test_test_list_db_error_path_is_graceful(self, _mocked):
        user = User.objects.create_user(
            username="student-db-error",
            password="testpass123",
            role="student",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:list"))

        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Tests are temporarily unavailable", status_code=503)

    def test_test_start_shows_locked_page_when_practice_needs_review(self):
        user = User.objects.create_user(
            username="student-needs-review-start",
            password="testpass123",
            role="student",
        )
        lesson = Lesson.objects.create(
            title="Lesson 2",
            standard=self.standard,
            content="Finish practice first",
        )
        UserLessonProgress.objects.create(user=user, lesson=lesson)
        practice_question = PracticeQuestion.objects.create(
            skill_set=self.skillset,
            question_text="2 + 2",
            choice_a="3",
            choice_b="4",
            choice_c="5",
            choice_d="6",
            correct_answer="B",
            order=1,
        )
        Attempt.objects.create(
            user=user,
            question=practice_question,
            selected="A",
            is_correct=False,
        )
        Attempt.objects.create(
            user=user,
            question=practice_question,
            selected="B",
            is_correct=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("assessments:start", args=[self.test.id]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This test is locked")
