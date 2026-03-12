from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


User = get_user_model()


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class LoginFlowTests(TestCase):
    def test_student_login_redirects_to_student_dashboard(self):
        user = User.objects.create_user(
            username="student1",
            password="testpass123",
            role="student",
        )

        response = self.client.post(
            reverse("login"),
            {"username": user.username, "password": "testpass123"},
        )

        self.assertRedirects(
            response,
            reverse("portals:student"),
            fetch_redirect_response=False,
        )

    def test_login_preserves_next_redirect_for_protected_pages(self):
        user = User.objects.create_user(
            username="student2",
            password="testpass123",
            role="student",
        )
        target_url = reverse("assessments:list")

        response = self.client.post(
            reverse("login"),
            {
                "username": user.username,
                "password": "testpass123",
                "next": target_url,
            },
        )

        self.assertRedirects(
            response,
            target_url,
            fetch_redirect_response=False,
        )
