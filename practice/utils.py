from .models import SkillSet, UserSkillProgress, Attempt
from assessments.models import Test
from curriculum.models import UserLessonProgress

def is_privileged_user(user):
    return bool(
        user
        and getattr(user, "is_authenticated", False)
        and (getattr(user, "role", "") in {"admin", "teacher"} or getattr(user, "is_superuser", False))
    )

def is_admin_user(user):
    return bool(
        user
        and getattr(user, "is_authenticated", False)
        and (getattr(user, "role", "") == "admin" or getattr(user, "is_superuser", False))
    )

def is_skillset_completed(user, skillset):
    if is_privileged_user(user):
        return True

    total_questions = skillset.practice_questions.count()
    if total_questions == 0:
        return False

    answered_questions = Attempt.objects.filter(
        user=user,
        question__skill_set=skillset,
    ).values("question_id").distinct().count()
    return answered_questions >= total_questions

def has_mastered_standard(user, standard):
    if is_privileged_user(user):
        return True

    lessons = standard.lessons.all()
    if not lessons.exists():
        return False

    completed_lessons = UserLessonProgress.objects.filter(
        user=user,
        lesson__in=lessons,
    ).values("lesson_id").distinct().count()
    if completed_lessons < lessons.count():
        return False

    skillsets = SkillSet.objects.filter(related_standards=standard).distinct()
    if not skillsets.exists():
        return False

    for skillset in skillsets:
        if not is_skillset_completed(user, skillset):
            return False

    return True

def evaluate_skillset_readiness(user, skillset):
    if is_privileged_user(user):
        return "ready"

    attempts = Attempt.objects.filter(user=user, question__skill_set=skillset)

    question_ids = attempts.values_list("question_id", flat=True).distinct()
    total_questions = question_ids.count()

    correct_attempts = attempts.filter(is_correct=True).count()
    total_attempts = attempts.count()

    avg_attempts_per_question = total_attempts / total_questions if total_questions else 0
    accuracy = correct_attempts / total_attempts if total_attempts else 0

    if avg_attempts_per_question > 2 or accuracy < 0.7:
        return "needs_review"
    return "ready"

def evaluate_test_readiness(user, test):
    if is_privileged_user(user):
        return "ready"

    for standard in test.standards.all():
        if not has_mastered_standard(user, standard):
            return "locked"

    related_skillsets = SkillSet.objects.filter(
        related_standards__in=test.standards.all()
    ).distinct()

    for skillset in related_skillsets:
        readiness = evaluate_skillset_readiness(user, skillset)
        if readiness != "ready":
            return "needs_review"

    return "ready"
