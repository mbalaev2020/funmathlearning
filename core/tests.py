from django.contrib.auth import get_user_model
from django.core import mail
from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.contrib.auth.tokens import default_token_generator
from unittest.mock import patch
from core.views_auth import build_email_verification_url, send_email_verification
from core.models import TeacherInformation, StudentInformation

from .views_auth import build_teacher_approval_token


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
        StudentInformation.objects.create(
            user=user,
            student_name="Student One",
            student_grade=4,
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

    def test_student_login_redirects_to_student_onboarding_until_form_is_completed(self):
        user = User.objects.create_user(
            username="student-onboard",
            password="testpass123",
            role="student",
        )

        response = self.client.post(
            reverse("login"),
            {"username": user.username, "password": "testpass123"},
        )

        self.assertRedirects(
            response,
            reverse("portals:student_onboarding"),
            fetch_redirect_response=False,
        )

    def test_student_login_skips_onboarding_after_prompt_was_already_seen(self):
        user = User.objects.create_user(
            username="student-seen",
            password="testpass123",
            role="student",
            student_onboarding_seen=True,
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

    def test_teacher_login_redirects_to_onboarding_until_forms_are_completed(self):
        teacher = User.objects.create_user(
            username="teacher-first-login",
            password="testpass123",
            role="teacher",
            is_active=True,
        )

        response = self.client.post(
            reverse("login"),
            {"username": teacher.username, "password": "testpass123"},
        )

        self.assertRedirects(
            response,
            reverse("portals:teacher_onboarding"),
            fetch_redirect_response=False,
        )

    def test_teacher_login_skips_onboarding_after_prompt_was_already_seen(self):
        teacher = User.objects.create_user(
            username="teacher-seen",
            password="testpass123",
            role="teacher",
            is_active=True,
            teacher_onboarding_seen=True,
        )

        response = self.client.post(
            reverse("login"),
            {"username": teacher.username, "password": "testpass123"},
        )

        self.assertRedirects(
            response,
            reverse("portals:teacher_dashboard"),
            fetch_redirect_response=False,
        )

    def test_teacher_login_redirects_to_teacher_dashboard_after_forms_are_completed(self):
        teacher = User.objects.create_user(
            username="teacher-returning",
            password="testpass123",
            role="teacher",
            is_active=True,
        )
        TeacherInformation.objects.create(
            user=teacher,
            full_name="Returning Teacher",
            school_name="Fun Learning Academy",
            school_email="returning@example.com",
        )
        StudentInformation.objects.create(
            user=teacher,
            student_name="Jordan Lee",
            student_grade=5,
        )

        response = self.client.post(
            reverse("login"),
            {"username": teacher.username, "password": "testpass123"},
        )

        self.assertRedirects(
            response,
            reverse("portals:teacher_dashboard"),
            fetch_redirect_response=False,
        )

    def test_student_home_does_not_show_teacher_dashboard_links(self):
        user = User.objects.create_user(
            username="student-nav",
            password="testpass123",
            role="student",
            is_superuser=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("core:home"))

        self.assertContains(response, "Student Dashboard")
        self.assertNotContains(response, "Teacher Dashboard")
        self.assertNotContains(response, "Enter HQ")
        self.assertContains(response, reverse("core:contact"))

    @override_settings(
        ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1", "funlearningmath.com"],
        SITE_BASE_URL="https://funlearningmath.com",
        DEBUG=False,
    )
    def test_localhost_is_not_redirected_to_canonical_host(self):
        response = self.client.get(
            reverse("practice:skillset_list"),
            HTTP_HOST="127.0.0.1:8000",
        )

        self.assertEqual(response.status_code, 200)

    @override_settings(
        DEBUG=False,
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        SITE_BASE_URL="https://funlearningmath.com",
    )
    def test_localhost_login_cookie_stays_local(self):
        user = User.objects.create_user(
            username="student-local",
            password="testpass123",
            role="student",
        )

        response = self.client.post(
            reverse("login"),
            {"username": user.username, "password": "testpass123"},
            HTTP_HOST="127.0.0.1:8000",
        )

        self.assertIn(settings.SESSION_COOKIE_NAME, response.cookies)
        session_cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(session_cookie["domain"], "")
        self.assertNotIn("Secure", session_cookie.output())

    @override_settings(
        DEBUG=False,
        SESSION_COOKIE_SECURE=True,
        CSRF_COOKIE_SECURE=True,
        ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1", "devbox.local"],
    )
    def test_http_host_login_cookie_is_not_marked_secure(self):
        user = User.objects.create_user(
            username="student-http",
            password="testpass123",
            role="student",
        )

        response = self.client.post(
            reverse("login"),
            {"username": user.username, "password": "testpass123"},
            HTTP_HOST="devbox.local:8000",
        )

        self.assertIn(settings.SESSION_COOKIE_NAME, response.cookies)
        session_cookie = response.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(session_cookie["domain"], "")
        self.assertNotIn("Secure", session_cookie.output())


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class EmailVerificationFlowTests(TestCase):
    def test_student_signup_sends_verification_email_and_keeps_user_inactive(self):
        response = self.client.post(
            reverse("core:register_student"),
            {
                "username": "newstudent",
                "email": "newstudent@example.com",
                "grade": "4",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        user = User.objects.get(username="newstudent")
        self.assertRedirects(
            response,
            reverse("core:verify_email_sent") + "?email=newstudent@example.com",
            fetch_redirect_response=False,
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertEqual(len(mail.outbox), 1)

    def test_verification_link_activates_student_account(self):
        user = User.objects.create_user(
            username="student3",
            email="student3@example.com",
            password="testpass123",
            role="student",
            is_active=False,
            email_verified=False,
        )
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        response = self.client.get(reverse("core:verify_email_confirm", args=[uid, token]))

        user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(user.is_active)
        self.assertTrue(user.email_verified)

    @patch("core.views_auth.send_email_verification", side_effect=Exception("mail down"))
    def test_student_signup_falls_back_to_active_login_when_verification_email_fails(self, _mock_verify):
        response = self.client.post(
            reverse("core:register_student"),
            {
                "username": "student-fallback",
                "email": "student-fallback@example.com",
                "grade": "4",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        user = User.objects.get(username="student-fallback")
        self.assertRedirects(
            response,
            reverse("portals:student"),
            fetch_redirect_response=False,
        )
        self.assertTrue(user.is_active)
        self.assertTrue(user.email_verified)
        self.assertEqual(str(self.client.session.get("_auth_user_id")), str(user.pk))

    @patch("core.views_auth.send_email_verification", side_effect=Exception("mail down"))
    def test_parent_signup_falls_back_to_active_login_when_verification_email_fails(self, _mock_verify):
        response = self.client.post(
            reverse("core:register_parent"),
            {
                "username": "parent-fallback",
                "email": "parent-fallback@example.com",
                "relationship": "Guardian",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        user = User.objects.get(username="parent-fallback")
        self.assertRedirects(
            response,
            reverse("core:link_child"),
            fetch_redirect_response=False,
        )
        self.assertTrue(user.is_active)
        self.assertTrue(user.email_verified)
        self.assertEqual(str(self.client.session.get("_auth_user_id")), str(user.pk))


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class TeacherSignupFallbackTests(TestCase):
    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="mathlearningsite@gmail.com",
        TEACHER_APPROVAL_EMAIL="mathlearningsite@gmail.com",
    )
    def test_teacher_signup_redirects_to_login_pending_when_emails_send(self):
        response = self.client.post(
            reverse("core:register_teacher"),
            {
                "username": "teacher-pending",
                "email": "teacher-pending@example.com",
                "teacher_access_code": "FLM-Teacher-2026",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        user = User.objects.get(username="teacher-pending")
        self.assertRedirects(
            response,
            reverse("core:login") + "?teacher_pending=1",
            fetch_redirect_response=False,
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertFalse(user.teacher_approved)

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="mathlearningsite@gmail.com",
        TEACHER_APPROVAL_EMAIL="mathlearningsite@gmail.com",
    )
    @patch("core.views_auth.send_mail", return_value=1)
    @patch("core.views_auth.send_email_verification", return_value=1)
    def test_teacher_signup_sends_approval_notice_to_mathlearningsite_email(self, _mock_verify, mock_send_mail):
        self.client.post(
            reverse("core:register_teacher"),
            {
                "username": "teacher-notify",
                "email": "teacher-notify@example.com",
                "teacher_access_code": "FLM-Teacher-2026",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        self.assertTrue(mock_send_mail.called)
        self.assertIn("mathlearningsite@gmail.com", mock_send_mail.call_args.kwargs["recipient_list"])

    @override_settings(
        TEACHER_APPROVAL_EMAIL="admin1@example.com, admin2@example.com",
        TEACHER_APPROVAL_EMAILS="admin1@example.com, admin2@example.com",
    )
    @patch("core.views_auth.send_email_verification", return_value=1)
    @patch("core.views_auth.send_mail", return_value=1)
    def test_teacher_signup_sends_approval_to_all_configured_recipients(
        self,
        mock_send_mail,
        _mock_send_email_verification,
    ):
        self.client.post(
            reverse("core:register_teacher"),
            {
                "username": "recipientteacher",
                "email": "recipientteacher@example.com",
                "teacher_access_code": "FLM-Teacher-2026",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        self.assertEqual(
            mock_send_mail.call_args.kwargs["recipient_list"],
            ["admin1@example.com", "admin2@example.com"],
        )

    @patch("core.views_auth.send_mail", side_effect=Exception("mail down"))
    def test_teacher_signup_stays_pending_when_approval_email_fails(self, _mock_send_mail):
        response = self.client.post(
            reverse("core:register_teacher"),
            {
                "username": "newteacher",
                "email": "teacher@example.com",
                "teacher_access_code": "FLM-Teacher-2026",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        user = User.objects.get(username="newteacher")
        self.assertRedirects(
            response,
            reverse("core:login") + "?teacher_pending=1&approval_email_failed=1",
            fetch_redirect_response=False,
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertFalse(user.teacher_approved)

    @patch("core.views_auth.send_email_verification", side_effect=Exception("mail down"))
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_teacher_signup_stays_pending_when_verification_email_fails(self, _mock_verify):
        response = self.client.post(
            reverse("core:register_teacher"),
            {
                "username": "teacher-verify-pending",
                "email": "teacher-verify-pending@example.com",
                "teacher_access_code": "FLM-Teacher-2026",
                "password1": "StrongPass123",
                "password2": "StrongPass123",
            },
        )

        user = User.objects.get(username="teacher-verify-pending")
        self.assertRedirects(
            response,
            reverse("core:login") + "?teacher_pending=1&verification_email_failed=1",
            fetch_redirect_response=False,
        )
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verified)
        self.assertFalse(user.teacher_approved)

    def test_teacher_approval_does_not_bypass_email_verification(self):
        user = User.objects.create_user(
            username="pendingapproval",
            email="pendingapproval@example.com",
            password="StrongPass123",
            role="teacher",
            is_active=False,
            email_verified=False,
            teacher_approved=False,
        )

        response = self.client.get(
            reverse("core:approve_teacher", args=[build_teacher_approval_token(user)])
        )

        user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(user.teacher_approved)
        self.assertFalse(user.email_verified)
        self.assertFalse(user.is_active)

    def test_teacher_verification_redirects_to_login_when_already_approved(self):
        user = User.objects.create_user(
            username="approvedteacher",
            email="approvedteacher@example.com",
            password="StrongPass123",
            role="teacher",
            is_active=False,
            email_verified=False,
            teacher_approved=True,
        )
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)

        response = self.client.get(
            reverse("core:verify_email_confirm", args=[uid, token])
        )

        user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(user.email_verified)
        self.assertTrue(user.is_active)
        self.assertContains(response, reverse("core:login") + "?email_verified=1")


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="https://funlearningmath.com",
    DEFAULT_FROM_EMAIL="mathlearningsite@gmail.com",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class VerificationEmailRegressionTests(TestCase):
    def test_build_email_verification_url_uses_site_url_not_mailto(self):
        user = User.objects.create_user(
            username="verify-link-user",
            email="verify-link@example.com",
            password="testpass123",
            role="student",
        )

        url = build_email_verification_url(user)

        self.assertTrue(url.startswith("https://funlearningmath.com/verify-email/"))
        self.assertNotIn("mailto:", url)

    def test_send_email_verification_uses_configured_from_email(self):
        user = User.objects.create_user(
            username="verify-mail-user",
            email="verify-mail@example.com",
            password="testpass123",
            role="student",
        )

        send_email_verification(user)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].from_email, "mathlearningsite@gmail.com")
        self.assertIn("/verify-email/", mail.outbox[0].body)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    SITE_BASE_URL="http://testserver",
)
class ContactPageTests(TestCase):
    def test_contact_page_renders_support_email(self):
        response = self.client.get(reverse("core:contact"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "mathlearningsite@gmail.com")
