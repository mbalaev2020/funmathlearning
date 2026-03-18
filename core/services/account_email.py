from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives, send_mail
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from core.models import AccountEmailEvent, TeacherApprovalRequest
from core.services.teacher_approval import build_teacher_approval_url


def build_email_verification_url(user, request=None):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    path = reverse("core:verify_email_confirm", args=[uid, token])
    if request is not None:
        return request.build_absolute_uri(path)
    return f"{settings.SITE_BASE_URL}{path}"


def _record_email_attempt(event, status, error_message=""):
    event.status = status
    event.last_attempt_at = timezone.now()
    event.last_error = error_message
    event.save(update_fields=["status", "last_attempt_at", "last_error"])
    return event


def _create_email_event(email_type, recipient_email, user=None, approval_request=None, context=None):
    return AccountEmailEvent.objects.create(
        user=user,
        teacher_approval_request=approval_request,
        email_type=email_type,
        recipient_email=recipient_email,
        context_snapshot=context or {},
    )


def get_teacher_approval_recipients():
    raw_recipients = getattr(settings, "TEACHER_APPROVAL_EMAILS", None)
    if raw_recipients in (None, ""):
        raw_recipients = getattr(settings, "TEACHER_APPROVAL_EMAIL", "")

    if isinstance(raw_recipients, str):
        candidates = raw_recipients.split(",")
    else:
        candidates = raw_recipients

    recipients = []
    for candidate in candidates:
        email = str(candidate).strip()
        if email and email not in recipients:
            recipients.append(email)

    if recipients:
        return recipients

    fallback_email = getattr(settings, "DEFAULT_FROM_EMAIL", "").strip()
    return [fallback_email] if fallback_email else []


def send_email_verification(user, request=None):
    verification_url = build_email_verification_url(user, request=request)
    event = _create_email_event(
        AccountEmailEvent.EmailType.EMAIL_VERIFICATION,
        user.email,
        user=user,
        context={"verification_url": verification_url},
    )
    context = {"user": user, "verification_url": verification_url}
    subject = render_to_string("core/email_verification_subject.txt", context).strip()
    text_body = render_to_string("core/email_verification_email.txt", context)
    html_body = render_to_string("core/email_verification_email.html", context)
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
        to=[user.email],
    )
    message.attach_alternative(html_body, "text/html")
    try:
        delivered = message.send(fail_silently=False)
        _record_email_attempt(event, AccountEmailEvent.Status.SENT if delivered > 0 else AccountEmailEvent.Status.FAILED)
        return delivered > 0
    except Exception as exc:
        _record_email_attempt(event, AccountEmailEvent.Status.FAILED, str(exc))
        return False


def send_teacher_approval_notification(approval_request, request=None):
    user = approval_request.user
    recipients = get_teacher_approval_recipients()

    approval_url = build_teacher_approval_url(approval_request, request=request)
    event = _create_email_event(
        AccountEmailEvent.EmailType.TEACHER_APPROVAL,
        ",".join(recipients),
        user=user,
        approval_request=approval_request,
        context={"approval_url": approval_url, "username": user.username},
    )
    approval_request.notification_last_attempt_at = timezone.now()
    approval_request.notification_last_error = ""
    approval_request.save(update_fields=["notification_last_attempt_at", "notification_last_error"])
    try:
        delivered = send_mail(
            subject="Teacher account approval needed",
            message=(
                f"A new teacher account is waiting for approval.\n\n"
                f"Username: {user.username}\n"
                f"Email: {user.email or 'No email provided'}\n"
                f"Role: {user.role}\n\n"
                f"Approve this teacher account:\n{approval_url}\n"
            ),
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=recipients,
            html_message=(
                "<p>A new teacher account is waiting for approval.</p>"
                f"<p><strong>Username:</strong> {user.username}<br>"
                f"<strong>Email:</strong> {user.email or 'No email provided'}<br>"
                f"<strong>Role:</strong> {user.role}</p>"
                f"<p><a href=\"{approval_url}\">Approve Teacher</a></p>"
                f"<p>Direct link: <a href=\"{approval_url}\">{approval_url}</a></p>"
            ),
            fail_silently=False,
        )
        approval_request.notification_status = (
            TeacherApprovalRequest.NotificationStatus.SENT
            if delivered > 0
            else TeacherApprovalRequest.NotificationStatus.FAILED
        )
        approval_request.save(update_fields=["notification_status"])
        _record_email_attempt(event, AccountEmailEvent.Status.SENT if delivered > 0 else AccountEmailEvent.Status.FAILED)
        return delivered > 0
    except Exception as exc:
        approval_request.notification_status = TeacherApprovalRequest.NotificationStatus.FAILED
        approval_request.notification_last_error = str(exc)
        approval_request.save(update_fields=["notification_status", "notification_last_error"])
        _record_email_attempt(event, AccountEmailEvent.Status.FAILED, str(exc))
        return False


def send_password_reset_email_request(form, request):
    email = (form.cleaned_data.get("email") or "").strip()
    users = list(form.get_users(email))
    if not users:
        return False

    events = [
        _create_email_event(
            AccountEmailEvent.EmailType.PASSWORD_RESET,
            user.email,
            user=user,
            context={"request_path": request.path, "username": user.username},
        )
        for user in users
    ]
    try:
        form.save(
            request=request,
            use_https=request.is_secure(),
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            email_template_name="core/password_reset_email.txt",
            subject_template_name="core/password_reset_subject.txt",
            token_generator=default_token_generator,
        )
        for event in events:
            _record_email_attempt(event, AccountEmailEvent.Status.SENT)
        return True
    except Exception as exc:
        for event in events:
            _record_email_attempt(event, AccountEmailEvent.Status.FAILED, str(exc))
        return False


def email_delivery_is_configured():
    backend = getattr(settings, "EMAIL_BACKEND", "")
    if "filebased" in backend or "locmem" in backend or "console" in backend:
        return True
    return bool(getattr(settings, "EMAIL_HOST_USER", "").strip() and getattr(settings, "EMAIL_HOST_PASSWORD", "").strip())
