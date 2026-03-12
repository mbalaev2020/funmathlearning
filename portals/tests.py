from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


User = get_user_model()


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class PortalAccessTests(TestCase):
    def test_student_cannot_open_teacher_dashboard(self):
        student = User.objects.create_user(
            username="student-lockout",
            password="testpass123",
            role="student",
        )
        self.client.force_login(student)

        response = self.client.get(reverse("portals:teacher_dashboard"))

        self.assertRedirects(response, reverse("core:home"))
