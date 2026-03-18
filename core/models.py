from django.db import models
from django.contrib.auth.models import AbstractUser

class User(AbstractUser):
    ROLE_CHOICES = [
        ("student", "Student"),
        ("teacher", "Teacher"),
        ("parent",  "Parent"),
        ("admin",   "Admin"),
    ]
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="student")
    email_verified = models.BooleanField(default=False)
    teacher_approved = models.BooleanField(default=False)
    teacher_onboarding_seen = models.BooleanField(default=False)
    # Optional but used by admin/templates; safe to add
    grade = models.PositiveSmallIntegerField(null=True, blank=True)


class TeacherInformation(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="teacher_information",
        limit_choices_to={"role": "teacher"},
    )
    full_name = models.CharField(max_length=150)
    school_name = models.CharField(max_length=150)
    school_email = models.EmailField()
    phone_number = models.CharField(max_length=30, blank=True)
    subjects_taught = models.CharField(max_length=150, blank=True)
    completed_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Teacher information for {self.user.username}"


class TeacherStudentInformation(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="teacher_student_information",
        limit_choices_to={"role": "teacher"},
    )
    student_name = models.CharField(max_length=150)
    student_grade = models.PositiveSmallIntegerField(null=True, blank=True)
    student_school = models.CharField(max_length=150, blank=True)
    guardian_name = models.CharField(max_length=150, blank=True)
    guardian_email = models.EmailField(blank=True)
    learning_notes = models.TextField(blank=True)
    completed_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Teacher student information for {self.user.username}"

class Classroom(models.Model):
    name = models.CharField(max_length=100)
    # give teacher a unique reverse accessor
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        limit_choices_to={'role': 'teacher'},
        related_name='classes_taught',
    )
    # students should be ManyToMany and have a distinct reverse accessor
    students = models.ManyToManyField(
        User,
        related_name='classes',
        limit_choices_to={'role': 'student'},
        blank=True,
    )

    def __str__(self):
        return self.name

class ParentLink(models.Model):
    parent = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='children_links',
        limit_choices_to={'role': 'parent'}
    )
    student = models.ForeignKey(
        User, on_delete=models.CASCADE,
        related_name='parent_links',
        limit_choices_to={'role': 'student'}
    )
    relationship = models.CharField(max_length=50, blank=True)

    class Meta:
        unique_together = ("parent", "student")


class TeacherApprovalRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    class NotificationStatus(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="teacher_approval_request",
        limit_choices_to={"role": "teacher"},
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teacher_reviews_completed",
    )
    decision_notes = models.TextField(blank=True)
    notification_status = models.CharField(
        max_length=16,
        choices=NotificationStatus.choices,
        default=NotificationStatus.PENDING,
    )
    notification_last_attempt_at = models.DateTimeField(null=True, blank=True)
    notification_last_error = models.TextField(blank=True)

    class Meta:
        ordering = ("-submitted_at",)

    def __str__(self):
        return f"{self.user.username} ({self.status})"


class AccountEmailEvent(models.Model):
    class EmailType(models.TextChoices):
        TEACHER_APPROVAL = "teacher_approval", "Teacher Approval"
        EMAIL_VERIFICATION = "email_verification", "Email Verification"
        PASSWORD_RESET = "password_reset", "Password Reset"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="account_email_events",
        null=True,
        blank=True,
    )
    teacher_approval_request = models.ForeignKey(
        TeacherApprovalRequest,
        on_delete=models.CASCADE,
        related_name="email_events",
        null=True,
        blank=True,
    )
    email_type = models.CharField(max_length=32, choices=EmailType.choices)
    recipient_email = models.EmailField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True)
    context_snapshot = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.email_type} -> {self.recipient_email} ({self.status})"
