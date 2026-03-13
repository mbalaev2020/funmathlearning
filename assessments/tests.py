from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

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
