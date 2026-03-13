from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from curriculum.models import Domain, Grade, Standard
from practice.models import PracticeQuestion, SkillSet


User = get_user_model()


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class PracticeAccessTests(TestCase):
    def setUp(self):
        self.grade = Grade.objects.create(level=3)
        self.domain = Domain.objects.create(grade=self.grade, name="Numbers", sort_order=1)
        self.standard = Standard.objects.create(
            domain=self.domain,
            code="3.01.02",
            description="Practice standard",
        )
        self.skillset = SkillSet.objects.create(title="Addition Practice")
        self.skillset.related_standards.add(self.standard)
        PracticeQuestion.objects.create(
            skill_set=self.skillset,
            question_text="What is 2 + 2?",
            choice_a="3",
            choice_b="4",
            choice_c="5",
            choice_d="6",
            correct_answer="B",
        )

    def test_logged_in_student_can_open_practice_start(self):
        user = User.objects.create_user(
            username="practice-student",
            password="testpass123",
            role="student",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("practice:start", args=[self.skillset.id]))

        self.assertEqual(response.status_code, 302)
        self.assertIn("/practice/skill/", response.url)

    def test_anonymous_user_is_sent_to_login_with_next(self):
        response = self.client.get(reverse("practice:start", args=[self.skillset.id]))

        self.assertRedirects(
            response,
            f"{settings.LOGIN_URL}?next={reverse('practice:start', args=[self.skillset.id])}",
            fetch_redirect_response=False,
        )
