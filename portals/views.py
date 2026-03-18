from django.contrib import messages
from django.shortcuts import redirect, render
from core.decorators import role_required
from core.forms import TeacherInformationForm, StudentInformationForm
from practice.models import UserSkillProgress, SkillSet
from assessments.models import Test, UserTest
from core.models import Classroom, ParentLink
from django.utils import timezone
from django.db.models import Prefetch


def teacher_onboarding_required(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "role", "") != "teacher":
        return False
    return (
        not getattr(user, "teacher_onboarding_seen", False)
        and not (
            hasattr(user, "teacher_information")
            and hasattr(user, "student_information")
        )
    )


def student_onboarding_required(user):
    if not getattr(user, "is_authenticated", False):
        return False
    if getattr(user, "role", "") != "student":
        return False
    return (
        not getattr(user, "student_onboarding_seen", False)
        and not hasattr(user, "student_information")
    )


@role_required("teacher")
def teacher_onboarding(request):
    if not teacher_onboarding_required(request.user):
        return redirect("portals:teacher_dashboard")

    if not request.user.teacher_onboarding_seen:
        request.user.teacher_onboarding_seen = True
        request.user.save(update_fields=["teacher_onboarding_seen"])

    teacher_instance = getattr(request.user, "teacher_information", None)
    student_instance = getattr(request.user, "student_information", None)
    teacher_form = TeacherInformationForm(request.POST or None, instance=teacher_instance, prefix="teacher")
    student_form = StudentInformationForm(request.POST or None, instance=student_instance, prefix="student")

    if request.method == "POST" and teacher_form.is_valid() and student_form.is_valid():
        teacher_info = teacher_form.save(commit=False)
        teacher_info.user = request.user
        teacher_info.save()

        student_info = student_form.save(commit=False)
        student_info.user = request.user
        student_info.save()

        messages.success(request, "Thanks. Your teacher and student information has been saved.")
        return redirect("portals:teacher_dashboard")

    return render(
        request,
        "portals/teacher_onboarding.html",
        {
            "teacher_form": teacher_form,
            "student_form": student_form,
        },
    )


@role_required("student")
def student_onboarding(request):
    if not student_onboarding_required(request.user):
        return redirect("portals:student")

    if not request.user.student_onboarding_seen:
        request.user.student_onboarding_seen = True
        request.user.save(update_fields=["student_onboarding_seen"])

    student_instance = getattr(request.user, "student_information", None)
    student_form = StudentInformationForm(request.POST or None, instance=student_instance, prefix="student")

    if request.method == "POST" and student_form.is_valid():
        student_info = student_form.save(commit=False)
        student_info.user = request.user
        student_info.save()
        messages.success(request, "Thanks. Your student information has been saved.")
        return redirect("portals:student")

    return render(
        request,
        "portals/student_onboarding.html",
        {
            "student_form": student_form,
        },
    )

@role_required('student')
def student_dashboard(request):
    if student_onboarding_required(request.user):
        return redirect("portals:student_onboarding")
    user = request.user
    progress = list(
        UserSkillProgress.objects
        .filter(user=user)
        .select_related("skill_set")
        .order_by("-updated_at")
    )
    tests = list(
        UserTest.objects
        .filter(user=user)
        .select_related("test", "test__grade")
        .order_by("-started_at")
    )

    completed_test_ids = {item.test_id for item in tests if item.completed}
    started_test_ids = {item.test_id for item in tests}
    mastered_skill_ids = {item.skill_set_id for item in progress if item.is_mastered}
    in_progress_records = [item for item in progress if not item.is_mastered]

    skillset_pool = SkillSet.objects.all().prefetch_related(
        Prefetch("related_standards__domain__grade")
    )
    if getattr(user, "grade", None):
        grade_skillsets = skillset_pool.filter(related_standards__domain__grade__level=user.grade).distinct()
    else:
        grade_skillsets = skillset_pool.distinct()

    next_skillsets = list(grade_skillsets.exclude(id__in=mastered_skill_ids)[:3])

    test_pool = Test.objects.select_related("grade").all()
    if getattr(user, "grade", None):
        grade_tests = list(test_pool.filter(grade__level=user.grade))
    else:
        grade_tests = list(test_pool)

    recommended_tests = [test for test in grade_tests if test.id not in completed_test_ids][:3]

    total_skillsets = grade_skillsets.count() or SkillSet.objects.count() or 1
    mastered_count = len(mastered_skill_ids)
    active_count = len(in_progress_records)
    test_completed_count = sum(1 for item in tests if item.completed)
    test_total_count = len(grade_tests) or len(tests) or 1

    recent_activity = []
    for item in progress[:4]:
        recent_activity.append({
            "title": item.skill_set.title,
            "meta": "Mastered" if item.is_mastered else "Worked on recently",
            "date": item.updated_at,
            "type": "Practice",
        })
    for item in tests[:3]:
        recent_activity.append({
            "title": item.test.title,
            "meta": "Completed test" if item.completed else "Test in progress",
            "date": item.finished_at or item.started_at,
            "type": "Test",
        })
    recent_activity.sort(key=lambda item: item["date"] or timezone.now(), reverse=True)

    return render(request, "portals/student_dashboard.html", {
        "progress": progress,
        "tests": tests,
        "grade_skillsets": grade_skillsets,
        "grade_tests": grade_tests,
        "next_skillsets": next_skillsets,
        "recommended_tests": recommended_tests,
        "recent_activity": recent_activity[:5],
        "mastered_count": mastered_count,
        "active_count": active_count,
        "total_skillsets": total_skillsets,
        "test_completed_count": test_completed_count,
        "test_total_count": test_total_count,
        "started_test_ids": started_test_ids,
        "student_grade_label": "Grade {}".format(user.grade) if getattr(user, "grade", None) and user.grade < 10 else ("SHSAT" if getattr(user, "grade", None) == 10 else ("SAT" if getattr(user, "grade", None) == 11 else "Personal Path")),
    })

@role_required('teacher')
def teacher_dashboard(request):
    if teacher_onboarding_required(request.user):
        return redirect("portals:teacher_onboarding")
    """
    Context provided:
      classes: [
        {"id": ..., "name": "...", "students": [
            {"id": ..., "username": "...", "grade": ..., "last_login": ..., "mastery_percent": int}
        ]}
      ]
      avg_mastery: average mastery % across all listed students (or None)
      active_today: number of students with last_login == today
      tests_unlocked: total count of unlocked tests across all listed students
    """
    class_qs = Classroom.objects.filter(teacher=request.user).prefetch_related("students")
    total_skillsets = SkillSet.objects.count() or 1
    all_tests = list(Test.objects.all())
    total_tests = len(all_tests) or 1
    today = timezone.localdate()

    classes = []
    student_count = 0
    sum_mastery = 0
    active_today = 0
    tests_unlocked = 0
    completed_tests_total = 0
    students_needing_attention = 0
    all_students = []

    def build_student_payload(u):
        nonlocal student_count, sum_mastery, active_today, tests_unlocked, completed_tests_total, students_needing_attention

        mastered = UserSkillProgress.objects.filter(user=u, is_mastered=True).count()
        mastery_percent = round((mastered / total_skillsets) * 100)

        user_tests = list(UserTest.objects.filter(user=u).select_related("test"))
        tests_completed = sum(1 for item in user_tests if item.completed)
        unlocked_for_student = sum(1 for t in all_tests if t.is_unlocked_for(u))
        last_test_date = None
        if user_tests:
            dated_tests = [item.finished_at or item.started_at for item in user_tests if (item.finished_at or item.started_at)]
            last_test_date = max(dated_tests) if dated_tests else None

        recent_skill = (
            UserSkillProgress.objects
            .filter(user=u)
            .select_related("skill_set")
            .order_by("-updated_at")
            .first()
        )

        last_active = recent_skill.updated_at if recent_skill else None
        if last_test_date and (not last_active or last_test_date > last_active):
            last_active = last_test_date

        readiness_label = "On Track"
        if mastery_percent < 40:
            readiness_label = "Needs Support"
            students_needing_attention += 1
        elif mastery_percent < 70:
            readiness_label = "Watch List"

        student_payload = {
            "id": u.id,
            "username": u.username,
            "grade": getattr(u, "grade", None),
            "last_login": u.last_login,
            "mastery_percent": mastery_percent,
            "mastered_skills": mastered,
            "tests_completed": tests_completed,
            "tests_total": total_tests,
            "tests_unlocked": unlocked_for_student,
            "recent_skill_title": recent_skill.skill_set.title if recent_skill else None,
            "last_active": last_active,
            "readiness_label": readiness_label,
        }
        all_students.append(student_payload)

        student_count += 1
        sum_mastery += mastery_percent
        completed_tests_total += tests_completed
        tests_unlocked += unlocked_for_student

        if getattr(u, "last_login", None) and u.last_login.date() == today:
            active_today += 1

        return student_payload

    for c in class_qs:
        students_list = []
        class_mastery_sum = 0
        class_active_today = 0

        for u in c.students.all():
            student_payload = build_student_payload(u)
            students_list.append(student_payload)
            class_mastery_sum += student_payload["mastery_percent"]
            if getattr(u, "last_login", None) and u.last_login.date() == today:
                class_active_today += 1

        class_avg_mastery = round(class_mastery_sum / len(students_list), 1) if students_list else None
        students_list.sort(key=lambda item: (item["mastery_percent"], item["username"]))

        classes.append({
            "id": c.id,
            "name": c.name,
            "students": students_list,
            "avg_mastery": class_avg_mastery,
            "active_today": class_active_today,
        })

    if not classes:
        fallback_students = []
        for u in request.user.__class__.objects.filter(role="student").order_by("username"):
            fallback_students.append(build_student_payload(u))

        fallback_students.sort(key=lambda item: (item["mastery_percent"], item["username"]))
        fallback_avg = round(sum(item["mastery_percent"] for item in fallback_students) / len(fallback_students), 1) if fallback_students else None
        classes.append({
            "id": "all-students",
            "name": "All Students",
            "students": fallback_students,
            "avg_mastery": fallback_avg,
            "active_today": active_today,
        })

    avg_mastery = round(sum_mastery / student_count, 1) if student_count else None
    all_students.sort(key=lambda item: (item["mastery_percent"], item["username"]))

    return render(request, "portals/teacher_dashboard.html", {
        "classes": classes,
        "avg_mastery": avg_mastery,
        "active_today": active_today,
        "tests_unlocked": tests_unlocked,
        "student_count": student_count,
        "completed_tests_total": completed_tests_total,
        "students_needing_attention": students_needing_attention,
        "students_snapshot": all_students[:8],
    })

@role_required("parent")
def parent_dashboard(request):
    links = ParentLink.objects.select_related("student").filter(parent=request.user)
    student_ids = [l.student_id for l in links]
    progress = UserSkillProgress.objects.filter(user_id__in=student_ids).select_related("skill_set")
    tests = UserTest.objects.filter(user_id__in=student_ids).select_related("test")
    return render(
        request,
        "portals/parent_dashboard.html",
        {"links": links, "progress": progress, "tests": tests},
    )
