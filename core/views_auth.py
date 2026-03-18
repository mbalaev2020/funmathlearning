import logging

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import LoginView
from django.contrib.auth.views import PasswordResetDoneView, PasswordResetView
from django.core.mail import send_mail
from django.core.mail import EmailMultiAlternatives
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.template.loader import render_to_string
from django.shortcuts import redirect, render
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .forms import StudentSignUpForm, TeacherSignUpForm, ParentSignUpForm, ForgotUsernameForm
from .models import User, ParentLink


APPROVAL_SALT = "teacher-approval"
UserModel = get_user_model()
logger = logging.getLogger(__name__)

class RoleAwareLoginView(LoginView):
    template_name = "core/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        next_url = self.get_redirect_url()
        if next_url:
            return next_url

        role = getattr(self.request.user, "role", "")
        if role == "teacher":
            if (
                not getattr(self.request.user, "teacher_onboarding_seen", False)
                and not (
                hasattr(self.request.user, "teacher_information")
                and hasattr(self.request.user, "student_information")
                )
            ):
                return reverse("portals:teacher_onboarding")
            return reverse("portals:teacher_dashboard")
        if role == "parent":
            return reverse("portals:parent")
        if role == "student":
            if (
                not getattr(self.request.user, "student_onboarding_seen", False)
                and not hasattr(self.request.user, "student_information")
            ):
                return reverse("portals:student_onboarding")
            return reverse("portals:student")
        return reverse("core:home")


def build_email_verification_url(user, request=None):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    path = reverse("core:verify_email_confirm", args=[uid, token])
    if request is not None:
        return request.build_absolute_uri(path)
    return f"{settings.SITE_BASE_URL}{path}"


def send_email_verification(user, request=None):
    verification_url = build_email_verification_url(user, request=request)
    context = {
        "user": user,
        "verification_url": verification_url,
    }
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
    sent_count = message.send(fail_silently=False)
    logger.info(
        "Verification email send returned %s for user=%s recipient=%s",
        sent_count,
        getattr(user, "username", ""),
        user.email,
    )
    return sent_count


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


def build_teacher_approval_token(user):
    return TimestampSigner(salt=APPROVAL_SALT).sign(str(user.pk))


def build_teacher_approval_url(token, request=None):
    if request is not None:
        host = request.get_host()
        if host and host not in {"127.0.0.1:8000", "localhost:8000"}:
            return request.build_absolute_uri(f"/teacher-approve/{token}/")
    return f"{settings.SITE_BASE_URL}/teacher-approve/{token}/"


def send_teacher_approval_email(user, approval_url):
    recipients = get_teacher_approval_recipients()
    if not recipients:
        logger.error(
            "Teacher approval email skipped for user %s because no approval recipients are configured.",
            user.pk,
        )
        return False

    delivered = send_mail(
        subject="Teacher account approval needed",
        message=(
            f"A new teacher account is waiting for approval.\n\n"
            f"Username: {user.username}\n"
            f"Email: {user.email or 'No email provided'}\n"
            f"Role: {user.role}\n\n"
            f"Approve this teacher account:\n{approval_url}\n\n"
            f"If the button does not open, paste the link into your browser."
        ),
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
        recipient_list=recipients,
        html_message=(
            "<p>A new teacher account is waiting for approval.</p>"
            f"<p><strong>Username:</strong> {user.username}<br>"
            f"<strong>Email:</strong> {user.email or 'No email provided'}<br>"
            f"<strong>Role:</strong> {user.role}</p>"
            f"<p><a href=\"{approval_url}\" "
            "style=\"display:inline-block;padding:12px 18px;border-radius:12px;"
            "background:#2563eb;color:#fff;text-decoration:none;font-weight:700;\">"
            "Approve Teacher</a></p>"
            f"<p>Direct link:<br><a href=\"{approval_url}\">{approval_url}</a></p>"
        ),
        fail_silently=False,
    )
    return delivered > 0


class LocalPasswordResetView(PasswordResetView):
    template_name = "core/password_reset_form.html"
    email_template_name = "core/password_reset_email.txt"
    subject_template_name = "core/password_reset_subject.txt"
    success_url = "/password-reset/done/"

    def form_valid(self, form: PasswordResetForm):
        response = super().form_valid(form)

        if settings.DEBUG:
            email = (form.cleaned_data.get("email") or "").strip()
            user = (
                User.objects.filter(email__iexact=email, is_active=True)
                .order_by("id")
                .first()
            )
            if user:
                uid = urlsafe_base64_encode(force_bytes(user.pk))
                token = default_token_generator.make_token(user)
                local_reset_link = self.request.build_absolute_uri(f"/reset/{uid}/{token}/")
                return render(
                    self.request,
                    "core/password_reset_done.html",
                    {
                        "local_reset_link": local_reset_link,
                        "local_reset_email": user.email,
                    },
                )

        return response


class LocalPasswordResetDoneView(PasswordResetDoneView):
    template_name = "core/password_reset_done.html"


@require_http_methods(["GET", "POST"])
def register_student(request):
    form = StudentSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        email_sent = False
        try:
            email_sent = send_email_verification(user, request=request) > 0
        except Exception:
            logger.exception(
                "Verification email failed during student signup for user=%s recipient=%s",
                getattr(user, "username", ""),
                user.email,
            )
            email_sent = False
        if not email_sent:
            user.email_verified = True
            user.is_active = True
            user.save(update_fields=["email_verified", "is_active"])
            login(request, user)
            return redirect("portals:student")
        sent_url = f"{reverse('core:verify_email_sent')}?email={user.email}"
        if not email_sent:
            sent_url += "&verification_email_failed=1"
        return redirect(sent_url)
    return render(request, "portals/register_student.html", {"form": form})


@require_http_methods(["GET", "POST"])
def register_teacher(request):
    form = TeacherSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        verification_email_sent = False
        try:
            verification_email_sent = send_email_verification(user, request=request) > 0
        except Exception:
            logger.exception(
                "Verification email failed during teacher signup for user=%s recipient=%s",
                getattr(user, "username", ""),
                user.email,
            )
            verification_email_sent = False
        approval_email_sent = False
        approval_token = build_teacher_approval_token(user)
        approval_url = build_teacher_approval_url(approval_token, request=request)
        try:
            approval_email_sent = send_teacher_approval_email(user, approval_url)
        except Exception:
            logger.exception(
                "Teacher approval email failed during signup for user=%s recipient=%s",
                getattr(user, "username", ""),
                ",".join(get_teacher_approval_recipients()),
            )
            approval_email_sent = False

        next_url = reverse("core:login") + "?teacher_pending=1"
        if not approval_email_sent:
            next_url += "&approval_email_failed=1"
        if not verification_email_sent:
            next_url += "&verification_email_failed=1"
        return redirect(next_url)
    return render(request, "portals/register_teacher.html", {"form": form})


@require_http_methods(["GET"])
def approve_teacher(request, token):
    try:
        user_id = TimestampSigner(salt=APPROVAL_SALT).unsign(token, max_age=60 * 60 * 24 * 7)
        user = User.objects.get(pk=user_id, role="teacher")
        user.teacher_approved = True
        user.is_active = user.email_verified
        user.save(update_fields=["teacher_approved", "is_active"])
        return render(
            request,
            "core/teacher_approval_result.html",
            {"approved_user": user, "approval_success": True},
        )
    except (BadSignature, SignatureExpired, User.DoesNotExist):
        return render(
            request,
            "core/teacher_approval_result.html",
            {"approval_success": False},
            status=400,
        )


@require_http_methods(["GET", "POST"])
def register_parent(request):
    form = ParentSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        email_sent = False
        try:
            email_sent = send_email_verification(user, request=request) > 0
        except Exception:
            logger.exception(
                "Verification email failed during parent signup for user=%s recipient=%s",
                getattr(user, "username", ""),
                user.email,
            )
            email_sent = False
        if not email_sent:
            user.email_verified = True
            user.is_active = True
            user.save(update_fields=["email_verified", "is_active"])
            login(request, user)
            return redirect("core:link_child")
        sent_url = f"{reverse('core:verify_email_sent')}?email={user.email}"
        if not email_sent:
            sent_url += "&verification_email_failed=1"
        return redirect(sent_url)
    return render(request, "portals/register_parent.html", {"form": form})


@require_http_methods(["GET"])
def verify_email_sent(request):
    return render(
        request,
        "core/email_verification_sent.html",
        {
            "submitted_email": (request.GET.get("email") or "").strip(),
            "teacher_pending": request.GET.get("teacher_pending") == "1",
            "teacher_approval_recipients": get_teacher_approval_recipients(),
            "approval_email_failed": request.GET.get("approval_email_failed") == "1",
            "verification_email_failed": request.GET.get("verification_email_failed") == "1",
            "show_local_email_hint": settings.DEBUG and "filebased" in settings.EMAIL_BACKEND,
            "local_email_path": settings.EMAIL_FILE_PATH,
        },
    )


@require_http_methods(["GET"])
def verify_email_confirm(request, uidb64, token):
    user = None
    verification_success = False
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
        user = UserModel.objects.get(pk=user_id)
        if default_token_generator.check_token(user, token):
            verification_success = True
            if not user.email_verified:
                user.email_verified = True
                if user.role != "teacher" or user.teacher_approved:
                    user.is_active = True
                user.save(update_fields=["email_verified", "is_active"])
    except (TypeError, ValueError, OverflowError, UserModel.DoesNotExist):
        verification_success = False

    next_url = reverse("core:login")
    if verification_success:
        if user and user.role == "student":
            next_url = reverse("core:login") + "?email_verified=1"
        elif user and user.role == "parent":
            next_url = reverse("core:login") + "?email_verified=1"
        elif user and user.role == "teacher":
            if user.teacher_approved:
                next_url = reverse("core:login") + "?email_verified=1"
            else:
                next_url = reverse("core:login") + "?teacher_pending=1"

    return render(
        request,
        "core/email_verification_result.html",
        {
            "verification_success": verification_success,
            "verified_user": user,
            "next_url": next_url,
        },
        status=200 if verification_success else 400,
    )


@login_required
@require_http_methods(["GET", "POST"])
def link_child(request):
    """Simple parent→student linking by username."""
    if request.user.role != "parent":
        return redirect("portals:student")

    if request.method == "POST":
        username = request.POST.get("student_username", "").strip()
        relationship = request.POST.get("relationship", "").strip()
        student = User.objects.filter(username=username, role="student").first()
        if not student:
            messages.error(request, "No student found with that username.")
        else:
            ParentLink.objects.get_or_create(
                parent=request.user,
                student=student,
                defaults={"relationship": relationship[:50]},
            )
            messages.success(request, f"Linked to {student.username}.")
            return redirect("portals:parent")

    return render(request, "portals/link_child.html", {})


@require_http_methods(["GET", "POST"])
def forgot_username(request):
    form = ForgotUsernameForm(request.POST or None)
    matched_user = None
    if request.method == "POST" and form.is_valid():
        email = (form.cleaned_data.get("email") or "").strip()
        matched_user = (
            User.objects.filter(email__iexact=email, is_active=True)
            .order_by("id")
            .first()
        )
        return render(
            request,
            "core/forgot_username.html",
            {
                "form": ForgotUsernameForm(),
                "submitted_email": email,
                "matched_user": matched_user,
            },
        )
    return render(request, "core/forgot_username.html", {"form": form})
