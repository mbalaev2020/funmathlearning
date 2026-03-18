from django.urls import path
from . import views

app_name = "portals"
urlpatterns = [
    path("student/onboarding/", views.student_onboarding, name="student_onboarding"),
    path("student/", views.student_dashboard, name="student"),
    path("teacher/onboarding/", views.teacher_onboarding, name="teacher_onboarding"),
    path("teacher/", views.teacher_dashboard, name="teacher_dashboard"),
    path("parent/",  views.parent_dashboard,  name="parent"),
]
