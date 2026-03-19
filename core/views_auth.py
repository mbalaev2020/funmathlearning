from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.contrib.auth.views import LoginView
from django.contrib.auth.views import PasswordResetDoneView, PasswordResetView
from django.core.signing import BadSignature, SignatureExpired
from django.shortcuts import redirect, render
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .forms import StudentSignUpForm, TeacherSignUpForm, ParentSignUpForm, ForgotUsernameForm
from .models import User, ParentLink
from .services.account_email import (
    build_email_verification_url as service_build_email_verification_url,
    get_teacher_approval_recipients,
    send_email_verification as service_send_email_verification,
    send_password_reset_email_request,
    send_teacher_approval_notification,
)
from .services.teacher_approval import (
    approve_teacher_request,
    get_or_create_teacher_approval_request,
    get_teacher_approval_request_from_token,
)

UserModel = get_user_model()

class RoleAwareLoginView(LoginView):
    template_name = "core/login.html"
    redirect_authenticated_user = True

    def get_success_url(self):
        next_url = self.get_redirect_url()
        if next_url:
            return next_url

        role = getattr(self.request.user, "role", "")
        if role == "teacher":
            has_onboarding_data = (
                hasattr(self.request.user, "teacher_information")
                and hasattr(self.request.user, "teacher_student_information")
            )
            if not getattr(self.request.user, "teacher_onboarding_seen", False) or not has_onboarding_data:
                return reverse("portals:teacher_onboarding")
            return reverse("portals:teacher_dashboard")
        if role == "parent":
            return reverse("portals:parent")
        if role == "student":
            return reverse("portals:student")
        return reverse("core:home")


def build_email_verification_url(user, request=None):
    return service_build_email_verification_url(user, request=request)


def send_email_verification(user, request=None):
    return service_send_email_verification(user, request=request)


def _render_register_tabs(
    request,
    *,
    active_role,
    student_form=None,
    teacher_form=None,
    parent_form=None,
):
    return render(
        request,
        "core/register_tabs.html",
        {
            "active_role": active_role,
            "student_form": student_form or StudentSignUpForm(),
            "teacher_form": teacher_form or TeacherSignUpForm(),
            "parent_form": parent_form or ParentSignUpForm(),
        },
    )


class LocalPasswordResetView(PasswordResetView):
    template_name = "core/password_reset_form.html"
    email_template_name = "core/password_reset_email.txt"
    subject_template_name = "core/password_reset_subject.txt"
    success_url = "/password-reset/done/"

    def form_valid(self, form: PasswordResetForm):
        email = (form.cleaned_data.get("email") or "").strip()
        user = (
            User.objects.filter(email__iexact=email, is_active=True)
            .order_by("id")
            .first()
        )
        email_sent = send_password_reset_email_request(form, self.request)
        local_reset_link = None
        if user and settings.ACCOUNT_EMAIL_SHOW_LOCAL_LINKS:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            local_reset_link = self.request.build_absolute_uri(f"/reset/{uid}/{token}/")

        self.request.session["password_reset_context"] = {
            "local_reset_link": local_reset_link,
            "local_reset_email": user.email if user else "",
            "submitted_email": email,
            "password_reset_email_failed": bool(user and not email_sent),
        }
        return redirect(self.success_url)


class LocalPasswordResetDoneView(PasswordResetDoneView):
    template_name = "core/password_reset_done.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        session_context = self.request.session.pop("password_reset_context", {})
        context.update(session_context)
        context["show_local_email_hint"] = settings.ACCOUNT_EMAIL_SHOW_LOCAL_LINKS and "filebased" in settings.EMAIL_BACKEND
        context["local_email_path"] = settings.EMAIL_FILE_PATH
        return context


def _handle_verification_outcome(request, user, next_success_url):
    if not settings.ACCOUNT_EMAIL_REQUIRE_VERIFICATION:
        user.email_verified = True
        user.is_active = True
        user.save(update_fields=["email_verified", "is_active"])
        login(request, user)
        return redirect(next_success_url)

    email_sent = False
    try:
        email_sent = bool(send_email_verification(user, request=request))
    except Exception:
        email_sent = False

    if not email_sent and settings.ACCOUNT_EMAIL_ALLOW_LOCAL_BYPASS:
        user.email_verified = True
        user.is_active = True
        user.save(update_fields=["email_verified", "is_active"])
        login(request, user)
        return redirect(next_success_url)

    sent_url = f"{reverse('core:verify_email_sent')}?email={user.email}"
    if not email_sent:
        sent_url += "&verification_email_failed=1"
    return redirect(sent_url)


@require_http_methods(["GET", "POST"])
def register_student(request):
    form = StudentSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        return _handle_verification_outcome(request, user, "portals:student")
    return _render_register_tabs(
        request,
        active_role="student",
        student_form=form,
    )


@require_http_methods(["GET", "POST"])
def register_teacher(request):
    form = TeacherSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        approval_request = get_or_create_teacher_approval_request(user)
        approval_email_sent = send_teacher_approval_notification(approval_request, request=request)

        next_url = reverse("core:login") + "?teacher_pending=1"
        if not approval_email_sent:
            next_url += "&approval_email_failed=1"
        return redirect(next_url)
    return _render_register_tabs(
        request,
        active_role="teacher",
        teacher_form=form,
    )


@require_http_methods(["GET"])
def approve_teacher(request, token):
    try:
        approval_request = get_teacher_approval_request_from_token(token)
        approval_request, changed = approve_teacher_request(
            approval_request,
            reviewer=request.user if request.user.is_authenticated else None,
            decision_notes="Approved from emailed teacher approval link.",
        )
        return render(
            request,
            "core/teacher_approval_result.html",
            {
                "approved_user": approval_request.user,
                "approval_success": changed,
                "approval_already_resolved": not changed,
                "approval_request": approval_request,
            },
        )
    except (BadSignature, SignatureExpired, User.DoesNotExist):
        return render(
            request,
            "core/teacher_approval_result.html",
            {"approval_success": False, "approval_invalid": True},
            status=400,
        )
    except Exception:
        return render(
            request,
            "core/teacher_approval_result.html",
            {"approval_success": False, "approval_invalid": True},
            status=400,
        )


@require_http_methods(["GET", "POST"])
def register_parent(request):
    form = ParentSignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        return _handle_verification_outcome(request, user, "core:link_child")
    return _render_register_tabs(
        request,
        active_role="parent",
        parent_form=form,
    )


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
            "show_local_email_hint": settings.ACCOUNT_EMAIL_SHOW_LOCAL_LINKS and "filebased" in settings.EMAIL_BACKEND,
            "local_email_path": settings.EMAIL_FILE_PATH,
            "local_bypass_enabled": settings.ACCOUNT_EMAIL_ALLOW_LOCAL_BYPASS,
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
