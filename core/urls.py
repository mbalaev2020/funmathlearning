# core/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from .views import register_view, home_view, grades_view, about, contact
from . import views_auth
from .forms import StyledAuthenticationForm

app_name = "core"

urlpatterns = [
    path("", home_view, name="home"),

    # ✅ About Page
    path("about/", about, name="about"),
    path("contact/", contact, name="contact"),

    path("register/", register_view, name="register"),

    # Login
    path(
        "login/",
        views_auth.RoleAwareLoginView.as_view(authentication_form=StyledAuthenticationForm),
        name="login",
    ),

    path(
        "password-reset/",
        views_auth.LocalPasswordResetView.as_view(),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        views_auth.LocalPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path("forgot-username/", views_auth.forgot_username, name="forgot_username"),
    path(
        "reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="core/password_reset_confirm.html",
            success_url="/reset/done/",
        ),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="core/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),

    # Grades
    path("grade/<slug:grade_id>/", grades_view, name="grade_detail"),

    # Per-role registration
    path("register/student/", views_auth.register_student, name="register_student"),
    path("register/teacher/", views_auth.register_teacher, name="register_teacher"),
    path("register/parent/",  views_auth.register_parent,  name="register_parent"),
    path("verify-email/sent/", views_auth.verify_email_sent, name="verify_email_sent"),
    path("verify-email/<uidb64>/<token>/", views_auth.verify_email_confirm, name="verify_email_confirm"),
    path("teacher-approve/<str:token>/", views_auth.approve_teacher, name="approve_teacher"),

    path("link-child/", views_auth.link_child, name="link_child"),
]
