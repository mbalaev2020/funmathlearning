from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from core.models import StudentInformation, TeacherInformation


User = get_user_model()


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class PortalAccessTests(TestCase):
    def test_teacher_can_open_teacher_dashboard(self):
        teacher = User.objects.create_user(
            username="teacher-ok",
            password="testpass123",
            role="teacher",
            is_active=True,
        )
        TeacherInformation.objects.create(
            user=teacher,
            full_name="Teacher Ok",
            school_name="Fun Learning Academy",
            school_email="teacher-ok@example.com",
        )
        StudentInformation.objects.create(
            user=teacher,
            student_name="Student One",
            student_grade=5,
        )
        self.client.force_login(teacher)

        response = self.client.get(reverse("portals:teacher_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Teacher Dashboard")

    def test_student_cannot_open_teacher_dashboard(self):
        student = User.objects.create_user(
            username="student-lockout",
            password="testpass123",
            role="student",
        )
        self.client.force_login(student)

        response = self.client.get(reverse("portals:teacher_dashboard"))

        self.assertRedirects(response, reverse("core:home"))

    def test_student_without_onboarding_is_redirected_to_student_onboarding(self):
        student = User.objects.create_user(
            username="student-new",
            password="testpass123",
            role="student",
        )
        self.client.force_login(student)

        response = self.client.get(reverse("portals:student"))

        self.assertRedirects(response, reverse("portals:student_onboarding"))

    def test_student_onboarding_is_only_shown_once(self):
        student = User.objects.create_user(
            username="student-once",
            password="testpass123",
            role="student",
        )
        self.client.force_login(student)

        first_response = self.client.get(reverse("portals:student"))

        self.assertRedirects(first_response, reverse("portals:student_onboarding"))

        student.refresh_from_db()
        self.assertTrue(student.student_onboarding_seen)

        second_response = self.client.get(reverse("portals:student"))

        self.assertEqual(second_response.status_code, 200)

    def test_student_can_submit_first_login_form(self):
        student = User.objects.create_user(
            username="student-form",
            password="testpass123",
            role="student",
        )
        self.client.force_login(student)

        response = self.client.post(
            reverse("portals:student_onboarding"),
            {
                "student-student_name": "Jordan Lee",
                "student-student_grade": "5",
                "student-student_school": "PS 10",
                "student-guardian_name": "Taylor Lee",
                "student-guardian_email": "taylor@example.com",
                "student-learning_notes": "Needs extra support with fractions.",
            },
        )

        self.assertRedirects(response, reverse("portals:student"))
        self.assertTrue(StudentInformation.objects.filter(user=student, student_name="Jordan Lee").exists())

    def test_teacher_without_onboarding_is_redirected_to_onboarding(self):
        teacher = User.objects.create_user(
            username="teacher-new",
            password="testpass123",
            role="teacher",
            is_active=True,
        )
        self.client.force_login(teacher)

        response = self.client.get(reverse("portals:teacher_dashboard"))

        self.assertRedirects(response, reverse("portals:teacher_onboarding"))

    def test_teacher_onboarding_is_only_shown_once(self):
        teacher = User.objects.create_user(
            username="teacher-once",
            password="testpass123",
            role="teacher",
            is_active=True,
        )
        self.client.force_login(teacher)

        first_response = self.client.get(reverse("portals:teacher_dashboard"))

        self.assertRedirects(first_response, reverse("portals:teacher_onboarding"))

        teacher.refresh_from_db()
        self.assertTrue(teacher.teacher_onboarding_seen)

        second_response = self.client.get(reverse("portals:teacher_dashboard"))

        self.assertEqual(second_response.status_code, 200)

    def test_teacher_can_submit_first_login_forms(self):
        teacher = User.objects.create_user(
            username="teacher-form",
            password="testpass123",
            role="teacher",
            is_active=True,
        )
        self.client.force_login(teacher)

        response = self.client.post(
            reverse("portals:teacher_onboarding"),
            {
                "teacher-full_name": "Ms. Rivera",
                "teacher-school_name": "Fun Learning Academy",
                "teacher-school_email": "rivera@example.com",
                "teacher-phone_number": "555-0100",
                "teacher-subjects_taught": "Math",
                "student-student_name": "Jordan Lee",
                "student-student_grade": "5",
                "student-student_school": "PS 10",
                "student-guardian_name": "Taylor Lee",
                "student-guardian_email": "taylor@example.com",
                "student-learning_notes": "Needs extra support with fractions.",
            },
        )

        self.assertRedirects(response, reverse("portals:teacher_dashboard"))
        self.assertTrue(TeacherInformation.objects.filter(user=teacher, full_name="Ms. Rivera").exists())
        self.assertTrue(StudentInformation.objects.filter(user=teacher, student_name="Jordan Lee").exists())
