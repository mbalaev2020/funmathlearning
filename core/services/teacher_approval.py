from django.conf import settings
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.urls import reverse
from django.utils import timezone

from core.models import TeacherApprovalRequest, User


APPROVAL_SALT = "teacher-approval"


def get_or_create_teacher_approval_request(user):
    if user.role != "teacher":
        raise ValueError("Teacher approval requests are only valid for teacher accounts.")
    approval_request, _created = TeacherApprovalRequest.objects.get_or_create(
        user=user,
        defaults={"status": TeacherApprovalRequest.Status.PENDING},
    )
    return approval_request


def build_teacher_approval_token(approval_request):
    return TimestampSigner(salt=APPROVAL_SALT).sign(str(approval_request.pk))


def build_teacher_approval_url(approval_request, request=None):
    token = build_teacher_approval_token(approval_request)
    path = reverse("core:approve_teacher", args=[token])
    if request is not None:
        host = request.get_host()
        if host and host not in {"127.0.0.1:8000", "localhost:8000"}:
            return request.build_absolute_uri(path)
    return f"{settings.SITE_BASE_URL}{path}"


def get_teacher_approval_request_from_token(token, max_age=60 * 60 * 24 * 7):
    request_id = TimestampSigner(salt=APPROVAL_SALT).unsign(token, max_age=max_age)
    return TeacherApprovalRequest.objects.select_related("user").get(pk=request_id)


def approve_teacher_request(approval_request, reviewer=None, decision_notes=""):
    if approval_request.status != TeacherApprovalRequest.Status.PENDING:
        return approval_request, False

    approval_request.status = TeacherApprovalRequest.Status.APPROVED
    approval_request.reviewed_at = timezone.now()
    approval_request.reviewed_by = reviewer if isinstance(reviewer, User) else None
    approval_request.decision_notes = decision_notes
    approval_request.save(
        update_fields=["status", "reviewed_at", "reviewed_by", "decision_notes"]
    )

    user = approval_request.user
    user.teacher_approved = True
    user.email_verified = True
    user.is_active = True
    user.save(update_fields=["teacher_approved", "email_verified", "is_active"])
    return approval_request, True


def reject_teacher_request(approval_request, reviewer=None, decision_notes=""):
    if approval_request.status != TeacherApprovalRequest.Status.PENDING:
        return approval_request, False

    approval_request.status = TeacherApprovalRequest.Status.REJECTED
    approval_request.reviewed_at = timezone.now()
    approval_request.reviewed_by = reviewer if isinstance(reviewer, User) else None
    approval_request.decision_notes = decision_notes
    approval_request.save(
        update_fields=["status", "reviewed_at", "reviewed_by", "decision_notes"]
    )

    user = approval_request.user
    user.teacher_approved = False
    user.is_active = False
    user.save(update_fields=["teacher_approved", "is_active"])
    return approval_request, True
