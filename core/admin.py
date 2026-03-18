from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import AccountEmailEvent, Classroom, ParentLink, TeacherApprovalRequest, User
from .services.teacher_approval import approve_teacher_request, reject_teacher_request

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    # grade exists on User per the model above
    list_display = ("username", "email", "role", "email_verified", "teacher_approved", "grade", "is_active", "last_login")
    list_filter  = ("role", "email_verified", "teacher_approved", "is_active", "is_staff")
    search_fields = ("username", "email")
    fieldsets = UserAdmin.fieldsets + (
        ("Role & Profile", {"fields": ("role", "grade", "email_verified", "teacher_approved")}),
    )

@admin.register(Classroom)
class ClassroomAdmin(admin.ModelAdmin):
    list_display = ("name", "teacher", "student_count")
    filter_horizontal = ("students",)

    def student_count(self, obj): return obj.students.count()
    student_count.short_description = "Students"

    # Teachers: only their own; admins/staff: all
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser or getattr(request.user, "role", "") != "teacher":
            return qs
        return qs.filter(teacher=request.user)

    def has_change_permission(self, request, obj=None):
        if obj and getattr(request.user, "role", "") == "teacher":
            return obj.teacher_id == request.user.id
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj and getattr(request.user, "role", "") == "teacher":
            return obj.teacher_id == request.user.id
        return super().has_delete_permission(request, obj)


@admin.register(ParentLink)
class ParentLinkAdmin(admin.ModelAdmin):
    list_display = ("parent", "student", "relationship")
    search_fields = ("parent__username", "student__username", "relationship")


@admin.action(description="Approve selected teacher requests")
def approve_selected_teacher_requests(modeladmin, request, queryset):
    for approval_request in queryset.select_related("user"):
        approve_teacher_request(
            approval_request,
            reviewer=request.user,
            decision_notes="Approved from Django admin bulk action.",
        )


@admin.action(description="Reject selected teacher requests")
def reject_selected_teacher_requests(modeladmin, request, queryset):
    for approval_request in queryset.select_related("user"):
        reject_teacher_request(
            approval_request,
            reviewer=request.user,
            decision_notes="Rejected from Django admin bulk action.",
        )


@admin.register(TeacherApprovalRequest)
class TeacherApprovalRequestAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "status",
        "notification_status",
        "submitted_at",
        "reviewed_at",
        "reviewed_by",
    )
    list_filter = ("status", "notification_status", "submitted_at", "reviewed_at")
    search_fields = ("user__username", "user__email", "notification_last_error")
    readonly_fields = (
        "submitted_at",
        "reviewed_at",
        "notification_last_attempt_at",
        "notification_last_error",
    )
    actions = (approve_selected_teacher_requests, reject_selected_teacher_requests)

    fieldsets = (
        (None, {"fields": ("user", "status", "reviewed_by", "decision_notes")}),
        (
            "Notification",
            {
                "fields": (
                    "notification_status",
                    "notification_last_attempt_at",
                    "notification_last_error",
                )
            },
        ),
        ("Timestamps", {"fields": ("submitted_at", "reviewed_at")}),
    )


@admin.register(AccountEmailEvent)
class AccountEmailEventAdmin(admin.ModelAdmin):
    list_display = ("email_type", "recipient_email", "status", "user", "created_at", "last_attempt_at")
    list_filter = ("email_type", "status", "created_at", "last_attempt_at")
    search_fields = ("recipient_email", "user__username", "user__email", "last_error")
    readonly_fields = ("created_at", "last_attempt_at", "last_error", "context_snapshot")
