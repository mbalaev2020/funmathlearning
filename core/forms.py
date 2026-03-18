from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.forms import UserCreationForm
from django.conf import settings
from .models import TeacherApprovalRequest, TeacherInformation, TeacherStudentInformation, User

class BaseSignUpForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("username", "email",)  # passwords handled by UserCreationForm

    # Never trust role from POST; set in save()
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        for f in ("username", "email", "password1", "password2"):
            self.fields[f].widget.attrs.update({
                "class": "form-control auth-input",
                "placeholder": self.fields[f].label,
            })

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            raise forms.ValidationError("Email is required.")
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

class StudentSignUpForm(BaseSignUpForm):
    grade = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Select your grade"),
            (3, "Grade 3"),
            (4, "Grade 4"),
            (5, "Grade 5"),
            (6, "Grade 6"),
            (7, "Grade 7"),
            (8, "Grade 8"),
            (10, "SHSAT"),
            (11, "SAT"),
        ],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["grade"].widget.attrs.update({"class": "form-control auth-input"})

    def save(self, commit = True):
        user = super().save(commit = False)
        user.role = "student"
        user.is_active = False
        user.email_verified = False
        grade = self.cleaned_data.get("grade")
        user.grade = int(grade) if grade not in (None, "") else None
        if commit:
            user.save()
        return user

class TeacherSignUpForm(BaseSignUpForm):
    teacher_access_code = forms.CharField(
        label="Teacher access code",
        max_length=100,
        help_text="Required for teacher account creation.",
        widget=forms.PasswordInput(),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher_access_code"].widget.attrs.update({
            "class": "form-control auth-input",
            "placeholder": self.fields["teacher_access_code"].label,
        })

    def clean_teacher_access_code(self):
        code = (self.cleaned_data.get("teacher_access_code") or "").strip()
        expected_code = getattr(settings, "TEACHER_SIGNUP_CODE", "")
        if not expected_code or code != expected_code:
            raise forms.ValidationError("Teacher access code is not valid.")
        return code

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            raise forms.ValidationError("Email is required.")

        existing_user = User.objects.filter(email__iexact=email).first()
        if existing_user is None:
            return email

        if existing_user.role == "teacher":
            pending_request = TeacherApprovalRequest.objects.filter(
                user=existing_user,
                status=TeacherApprovalRequest.Status.PENDING,
            ).exists()
            if pending_request:
                raise forms.ValidationError(
                    "A teacher account with this email is already waiting for approval."
                )

        raise forms.ValidationError("An account with this email already exists.")

    def save(self, commit = True):
        user = super().save(commit = False)
        user.role = "teacher"
        user.is_active = False
        user.email_verified = False
        user.is_staff = False
        user.is_superuser = False
        if commit:
            user.save()
        return user

class ParentSignUpForm(BaseSignUpForm):
    relationship = forms.CharField(max_length = 50, required = False, help_text = "e.g., Mother, Father, Guardian")

    def save(self, commit = True):
        user = super().save(commit = False)
        user.role = "parent"
        user.is_active = False
        user.email_verified = False
        if commit:
            user.save()
        #relationship is used later if they link a child
        user._relationship = self.cleaned_data.get("relationship")
        return user

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["relationship"].widget.attrs.update({
            "class": "form-control auth-input",
            "placeholder": self.fields["relationship"].label,
        })


class StyledAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("username", "password"):
            self.fields[name].widget.attrs.update({
                "class": "form-control auth-input",
                "placeholder": self.fields[name].label,
            })


class ForgotUsernameForm(forms.Form):
    email = forms.EmailField()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update({
            "class": "form-control auth-input",
            "placeholder": "Email",
        })


class TeacherInformationForm(forms.ModelForm):
    class Meta:
        model = TeacherInformation
        fields = ("full_name", "school_name", "school_email", "phone_number", "subjects_taught")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.fields:
            self.fields[name].widget.attrs.update({
                "class": "form-control auth-input",
                "placeholder": self.fields[name].label,
            })


class TeacherStudentInformationForm(forms.ModelForm):
    student_grade = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Select student grade"),
            (3, "Grade 3"),
            (4, "Grade 4"),
            (5, "Grade 5"),
            (6, "Grade 6"),
            (7, "Grade 7"),
            (8, "Grade 8"),
            (10, "SHSAT"),
            (11, "SAT"),
        ],
    )

    class Meta:
        model = TeacherStudentInformation
        fields = ("student_name", "student_grade", "student_school", "guardian_name", "guardian_email", "learning_notes")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in self.fields:
            self.fields[name].widget.attrs.update({
                "class": "form-control auth-input",
                "placeholder": self.fields[name].label,
            })
        self.fields["learning_notes"].widget = forms.Textarea(attrs={
            "class": "form-control auth-input",
            "placeholder": "Learning notes",
            "rows": 4,
        })

    def clean_student_grade(self):
        grade = self.cleaned_data.get("student_grade")
        if grade in (None, ""):
            return None
        return int(grade)
