from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand

from core.models import AccountEmailEvent, TeacherApprovalRequest
from core.services.account_email import get_teacher_approval_recipients


class Command(BaseCommand):
    help = "Print safe VPS email diagnostics and optionally send a test email."

    def add_arguments(self, parser):
        parser.add_argument(
            "--test-recipient",
            default="",
            help="Optional inbox to receive a live SMTP test email.",
        )

    def handle(self, *args, **options):
        self.stdout.write(f"EMAIL_BACKEND: {settings.EMAIL_BACKEND}")
        self.stdout.write(
            f"DEFAULT_FROM_EMAIL: {getattr(settings, 'DEFAULT_FROM_EMAIL', '')}"
        )
        self.stdout.write(f"SITE_BASE_URL: {getattr(settings, 'SITE_BASE_URL', '')}")
        self.stdout.write(
            f"TEACHER_APPROVAL_RECIPIENTS: {get_teacher_approval_recipients()}"
        )
        self.stdout.write(
            f"EMAIL_HOST_SET: {bool(getattr(settings, 'EMAIL_HOST', '').strip())}"
        )
        self.stdout.write(f"EMAIL_PORT: {getattr(settings, 'EMAIL_PORT', '')}")
        self.stdout.write(f"EMAIL_USE_TLS: {getattr(settings, 'EMAIL_USE_TLS', False)}")
        self.stdout.write(f"EMAIL_USE_SSL: {getattr(settings, 'EMAIL_USE_SSL', False)}")
        self.stdout.write(
            "EMAIL_HOST_USER_SET: "
            f"{bool(getattr(settings, 'EMAIL_HOST_USER', '').strip())}"
        )
        self.stdout.write(
            "EMAIL_HOST_PASSWORD_SET: "
            f"{bool(getattr(settings, 'EMAIL_HOST_PASSWORD', '').strip())}"
        )
        self.stdout.write(
            "ACCOUNT_EMAIL_REQUIRE_VERIFICATION: "
            f"{getattr(settings, 'ACCOUNT_EMAIL_REQUIRE_VERIFICATION', None)}"
        )
        self.stdout.write(
            "ACCOUNT_EMAIL_ALLOW_LOCAL_BYPASS: "
            f"{getattr(settings, 'ACCOUNT_EMAIL_ALLOW_LOCAL_BYPASS', None)}"
        )

        latest_request = (
            TeacherApprovalRequest.objects.select_related("user")
            .order_by("-submitted_at")
            .first()
        )
        if latest_request:
            self.stdout.write(
                "LATEST_APPROVAL_REQUEST: "
                f"{latest_request.user.username} "
                f"{latest_request.user.email} "
                f"{latest_request.status} "
                f"{latest_request.notification_status}"
            )
            self.stdout.write(
                "LATEST_APPROVAL_REQUEST_ERROR: "
                f"{latest_request.notification_last_error or '<empty>'}"
            )
        else:
            self.stdout.write("LATEST_APPROVAL_REQUEST: <none>")

        recent_events = (
            AccountEmailEvent.objects.select_related("user")
            .order_by("-created_at")[:8]
        )
        for event in recent_events:
            self.stdout.write(
                "EMAIL_EVENT: "
                f"{event.created_at.isoformat()} "
                f"{event.email_type} "
                f"{event.recipient_email} "
                f"{event.status} "
                f"{event.last_error or '<empty>'}"
            )

        recipient = (options.get("test_recipient") or "").strip()
        self.stdout.write(f"TEST_RECIPIENT: {recipient or '<empty>'}")
        if not recipient:
            return

        try:
            delivered = send_mail(
                subject="FunLearningMath VPS email diagnostic",
                message="This is a live SMTP diagnostic email from the VPS.",
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
                recipient_list=[recipient],
                fail_silently=False,
            )
            self.stdout.write(f"TEST_EMAIL_SENT_COUNT: {delivered}")
        except Exception as exc:
            self.stdout.write(f"TEST_EMAIL_ERROR: {exc!r}")
