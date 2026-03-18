from django.db.models import Prefetch
from django.shortcuts import render, redirect
from curriculum.models import Grade, Domain, Standard
from .forms import StudentSignUpForm, TeacherSignUpForm, ParentSignUpForm


def register_view(request):
    """
    /register/ shows a tabbed chooser with all three forms.
    Still supports ?role=teacher|parent|student deep links.
    """
    role = (request.GET.get("role") or "").lower()

    if role == "teacher":
        return redirect("register_teacher")

    if role == "parent":
        return redirect("register_parent")

    if role == "student":
        return redirect("register_student")

    ctx = {
        "student_form": StudentSignUpForm(),
        "teacher_form": TeacherSignUpForm(),
        "parent_form": ParentSignUpForm(),
    }

    return render(request, "core/register_tabs.html", ctx)


def home_view(request):
    grades = Grade.objects.all()

    user = request.user
    show_teacher_card = False

    if user.is_authenticated:
        role = getattr(user, "role", None)
        show_teacher_card = role == "teacher" or role == "admin" or (
            user.is_superuser and role not in {"student", "teacher", "parent"}
        )

    return render(request, "core/home.html", {
        "grades": grades,
        "show_teacher_card": show_teacher_card,
    })


def grades_view(request, grade_id):
    """
    Accepts '3'..'8', 'SHSAT'->10, 'SAT'->11; loads Grade and related content.
    """
    s = str(grade_id).strip().upper()

    if s == "SHSAT":
        level = 10
    elif s == "SAT":
        level = 11
    else:
        try:
            level = int(s)
        except ValueError:
            return render(request, "core/grade_detail.html", {
                "page_title": "Not Found",
                "description": "Invalid grade.",
                "grade": None,
            })

    grade = (
        Grade.objects
        .prefetch_related(
            Prefetch(
                "domains",
                queryset=Domain.objects.order_by("sort_order", "name").prefetch_related(
                    Prefetch("standards", queryset=Standard.objects.order_by("code"))
                ),
            )
        )
        .filter(level=level)
        .first()
    )

    if not grade:
        return render(request, "core/grade_detail.html", {
            "page_title": "Not Found",
            "description": "No data available for this grade.",
            "grade": None,
        })

    return render(request, "core/grade_detail.html", {
        "grade": grade,
        "page_title": str(grade),
        "description": f"Explore domains and standards for {grade}.",
    })


# ✅ NEW ABOUT PAGE VIEW
def about(request):
    return render(request, "core/about.html")


def contact(request):
    return render(
        request,
        "core/contact.html",
        {"contact_email": "mathlearningsite@gmail.com"},
    )
