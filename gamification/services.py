from __future__ import annotations

from datetime import date
import random

from django.db.models import Prefetch
from django.urls import reverse
from django.utils.text import slugify

from assessments.models import Test, UserTest
from curriculum.models import Domain, Grade, Lesson, Standard, UserLessonProgress
from practice.models import SkillSet, UserSkillProgress

from .models import Badge, GardenState, LoginStreak, Plant, UserGradeTreeAssignment, UserProgress


TREE_ASSIGNMENT_GRADE_LEVELS = (3, 4, 5, 6, 7, 8, 10, 11)

TREE_IDENTITY_POOL = (
    {"tree_type": "blossom", "display_name": "Cherry Blossom", "palette_family": "rose", "wind_state": "petal_drift"},
    {"tree_type": "maple", "display_name": "Maple", "palette_family": "amber", "wind_state": "leaf_sway"},
    {"tree_type": "oak", "display_name": "Oak", "palette_family": "meadow", "wind_state": "canopy_sway"},
    {"tree_type": "willow", "display_name": "Willow", "palette_family": "jade", "wind_state": "ribbon_breeze"},
    {"tree_type": "jacaranda", "display_name": "Jacaranda", "palette_family": "violet", "wind_state": "blossom_sway"},
    {"tree_type": "birch", "display_name": "Birch", "palette_family": "silver", "wind_state": "leaf_sway"},
    {"tree_type": "shsat", "display_name": "Ginkgo", "palette_family": "ember", "wind_state": "fan_breeze"},
    {"tree_type": "elm", "display_name": "Elm", "palette_family": "grove", "wind_state": "canopy_sway"},
)

TREE_IDENTITY_BY_TYPE = {
    identity["tree_type"]: identity
    for identity in TREE_IDENTITY_POOL
}

DEFAULT_TREE_IDENTITY = {
    "tree_type": "blossom",
    "display_name": "Learning Tree",
    "palette_family": "sky",
    "wind_state": "light_breeze",
}

TREE_GROWTH_STAGES = [
    {
        "index": 0,
        "key": "seed",
        "label": "Seed",
        "min_progress": 0.0,
        "requires_completed_lessons": False,
        "bloom_state": "resting",
        "bloom_label": "Resting",
        "description": "Complete your first lesson to plant this tree.",
    },
    {
        "index": 1,
        "key": "sprout",
        "label": "Sprout",
        "min_progress": 0.0,
        "requires_completed_lessons": True,
        "bloom_state": "resting",
        "bloom_label": "Resting",
        "description": "This tree has started growing from completed lessons.",
    },
    {
        "index": 2,
        "key": "sapling",
        "label": "Sapling",
        "min_progress": 0.15,
        "requires_completed_lessons": True,
        "bloom_state": "resting",
        "bloom_label": "Resting",
        "description": "This tree is established and still growing upward.",
    },
    {
        "index": 3,
        "key": "young_tree",
        "label": "Young Tree",
        "min_progress": 0.5,
        "requires_completed_lessons": True,
        "bloom_state": "budding",
        "bloom_label": "Budding",
        "description": "More than half of this grade path is complete.",
    },
    {
        "index": 4,
        "key": "full_tree",
        "label": "Full Tree",
        "min_progress": 1.0,
        "requires_completed_lessons": True,
        "bloom_state": "full_bloom",
        "bloom_label": "Full Bloom",
        "description": "Every lesson in this grade path is complete.",
    },
]


def _node_id(prefix, raw_value):
    slug = slugify(str(raw_value))
    return f"{prefix}-{slug or raw_value}"


def _build_tree_node(
    node_id,
    label,
    node_type,
    depth,
    sort_key,
    status_label,
    parent_id=None,
    is_completed=False,
    is_current_focus=False,
):
    return {
        "id": node_id,
        "label": label,
        "node_type": node_type,
        "parent_id": parent_id,
        "depth": depth,
        "sort_key": sort_key,
        "status_label": status_label,
        "is_completed": is_completed,
        "is_current_focus": is_current_focus,
        "child_count": 0,
    }


def _add_tree_edge(edges, from_node_id, to_node_id, relationship_type="contains"):
    edges.append({
        "from_node_id": from_node_id,
        "to_node_id": to_node_id,
        "relationship_type": relationship_type,
    })


def _apply_child_counts(nodes, edges):
    child_counts = {}
    for edge in edges:
        child_counts[edge["from_node_id"]] = child_counts.get(edge["from_node_id"], 0) + 1
    for node in nodes:
        node["child_count"] = child_counts.get(node["id"], 0)


def _lesson_status_label(is_completed):
    return "completed" if is_completed else "not_started"


def _build_tree_hierarchy(user, grade_obj, grade_tree):
    root_id = _node_id("grade", grade_obj.level)
    nodes = [
        _build_tree_node(
            node_id=root_id,
            label=str(grade_obj),
            node_type="grade",
            depth=0,
            sort_key=f"grade-{grade_obj.level:03d}",
            status_label=grade_tree["status_label"],
            is_completed=grade_tree["status_label"] == "completed",
        )
    ]
    edges = []
    has_incomplete_structure = False
    fallback_message = ""

    domains = list(
        Domain.objects.filter(grade=grade_obj)
        .order_by("sort_order", "name")
        .prefetch_related(
            Prefetch(
                "standards",
                queryset=Standard.objects.order_by("code").prefetch_related(
                    Prefetch("lessons", queryset=Lesson.objects.order_by("title"))
                ),
            )
        )
    )
    completed_lesson_ids = set(
        UserLessonProgress.objects.filter(
            user=user,
            lesson__standard__domain__grade=grade_obj,
        ).values_list("lesson_id", flat=True)
    )
    first_incomplete_lesson_id = None

    for domain_index, domain in enumerate(domains, start=1):
        standards = list(domain.standards.all())
        domain_lessons = [
            lesson
            for standard in standards
            for lesson in standard.lessons.all()
        ]
        completed_domain_lessons = sum(
            1 for lesson in domain_lessons if lesson.id in completed_lesson_ids
        )
        domain_total_lessons = len(domain_lessons)
        domain_node_id = _node_id("domain", domain.slug or domain.name)
        nodes.append(
            _build_tree_node(
                node_id=domain_node_id,
                label=domain.name,
                node_type="domain",
                depth=1,
                sort_key=f"1-{domain.sort_order:03d}-{domain.name.lower()}",
                status_label=_status_label_for_counts(
                    completed_domain_lessons,
                    domain_total_lessons,
                ),
                parent_id=root_id,
                is_completed=domain_total_lessons > 0 and completed_domain_lessons >= domain_total_lessons,
            )
        )
        _add_tree_edge(edges, root_id, domain_node_id)

        if not standards:
            has_incomplete_structure = True
            continue

        for standard_index, standard in enumerate(standards, start=1):
            lessons = list(standard.lessons.all())
            completed_standard_lessons = sum(
                1 for lesson in lessons if lesson.id in completed_lesson_ids
            )
            standard_total_lessons = len(lessons)
            standard_node_id = _node_id("standard", standard.code)
            nodes.append(
                _build_tree_node(
                    node_id=standard_node_id,
                    label=standard.code,
                    node_type="standard",
                    depth=2,
                    sort_key=(
                        f"2-{domain.sort_order:03d}-{domain_index:03d}-"
                        f"{standard_index:03d}-{standard.code.lower()}"
                    ),
                    status_label=_status_label_for_counts(
                        completed_standard_lessons,
                        standard_total_lessons,
                    ),
                    parent_id=domain_node_id,
                    is_completed=standard_total_lessons > 0 and completed_standard_lessons >= standard_total_lessons,
                )
            )
            _add_tree_edge(edges, domain_node_id, standard_node_id)

            if not lessons:
                has_incomplete_structure = True
                continue

            for lesson_index, lesson in enumerate(lessons, start=1):
                lesson_completed = lesson.id in completed_lesson_ids
                if not lesson_completed and first_incomplete_lesson_id is None:
                    first_incomplete_lesson_id = lesson.id
                lesson_node_id = _node_id("lesson", lesson.id)
                nodes.append(
                    _build_tree_node(
                        node_id=lesson_node_id,
                        label=lesson.title,
                        node_type="lesson",
                        depth=3,
                        sort_key=(
                            f"3-{domain.sort_order:03d}-{domain_index:03d}-"
                            f"{standard_index:03d}-{lesson_index:03d}-{lesson.title.lower()}"
                        ),
                        status_label=_lesson_status_label(lesson_completed),
                        parent_id=standard_node_id,
                        is_completed=lesson_completed,
                        is_current_focus=not lesson_completed and first_incomplete_lesson_id == lesson.id,
                    )
                )
                _add_tree_edge(edges, standard_node_id, lesson_node_id)

    if not domains:
        has_incomplete_structure = True
        fallback_message = "This tree does not have any curriculum branches yet."
    elif not edges:
        has_incomplete_structure = True
        fallback_message = "This tree can only show a basic outline right now."
    elif has_incomplete_structure:
        fallback_message = "Some parts of this tree are still being mapped, so a partial layout is shown."

    _apply_child_counts(nodes, edges)

    return {
        "root_id": root_id,
        "depth_count": (max(node["depth"] for node in nodes) + 1) if nodes else 0,
        "has_incomplete_structure": has_incomplete_structure,
        "fallback_message": fallback_message,
        "nodes": nodes,
        "edges": edges,
    }


def get_domain_queryset_for_user(user):
    queryset = Domain.objects.select_related("grade").order_by(
        "grade__level",
        "sort_order",
        "name",
    )
    grade = getattr(user, "grade", None)
    if grade:
        queryset = queryset.filter(grade__level=grade)
    return queryset.distinct()


def get_domain_for_user(user, slug):
    return get_domain_queryset_for_user(user).filter(slug=slug).first()


def get_skillset_queryset_for_user(user):
    queryset = SkillSet.objects.all().prefetch_related("related_standards__domain__grade")
    grade = getattr(user, "grade", None)
    if grade:
        filtered = queryset.filter(related_standards__domain__grade__level=grade).distinct()
        if filtered.exists():
            return filtered
    return queryset.distinct()


def get_test_queryset_for_user(user):
    queryset = Test.objects.select_related("grade").all()
    grade = getattr(user, "grade", None)
    if grade:
        filtered = queryset.filter(grade__level=grade)
        if filtered.exists():
            return filtered
    return queryset


def get_mastery_snapshot(user):
    scoped_skillsets = get_skillset_queryset_for_user(user)
    total_skillsets = scoped_skillsets.count()
    progress_rows = UserSkillProgress.objects.filter(
        user=user,
        skill_set__in=scoped_skillsets,
    )
    mastered_count = progress_rows.filter(is_mastered=True).count()
    active_count = progress_rows.filter(is_mastered=False).count()
    return {
        "total_skillsets": total_skillsets,
        "mastered_count": mastered_count,
        "active_count": active_count,
        "mastery_percent": round((mastered_count / total_skillsets) * 100) if total_skillsets else 0,
    }


def get_test_snapshot(user):
    scoped_tests = list(get_test_queryset_for_user(user))
    user_tests = list(
        UserTest.objects.filter(user=user, test__in=scoped_tests).select_related("test")
    )
    completed_tests = sum(1 for item in user_tests if item.completed)
    return {
        "tests": scoped_tests,
        "user_tests": user_tests,
        "completed_tests": completed_tests,
        "total_tests": len(scoped_tests),
    }


def _growth_stage_for_percent(percent_complete):
    if percent_complete >= 100:
        return "bloomed"
    if percent_complete >= 50:
        return "budding"
    return "seedling"


def _theme_for_health_score(health_score):
    if health_score >= 80:
        return "spring"
    if health_score >= 55:
        return "summer"
    if health_score >= 30:
        return "autumn"
    return "winter"


def _resolve_tree_growth_stage(completed_lessons, total_lessons):
    if total_lessons <= 0 or completed_lessons <= 0:
        return TREE_GROWTH_STAGES[0]

    progress_ratio = completed_lessons / total_lessons
    resolved_stage = TREE_GROWTH_STAGES[0]
    for stage in TREE_GROWTH_STAGES:
        if stage["requires_completed_lessons"] and completed_lessons <= 0:
            continue
        if progress_ratio >= stage["min_progress"]:
            resolved_stage = stage
    return resolved_stage


def _resolve_stage_progress(progress_ratio, resolved_stage):
    if resolved_stage["key"] == "seed":
        return 0.0
    if resolved_stage["key"] == "full_tree":
        return 1.0

    current_index = resolved_stage["index"]
    stage_start = resolved_stage["min_progress"]
    next_stage = TREE_GROWTH_STAGES[min(current_index + 1, len(TREE_GROWTH_STAGES) - 1)]
    stage_end = next_stage["min_progress"] if next_stage["index"] != current_index else 1.0
    span = max(stage_end - stage_start, 0.001)
    return round(min(max((progress_ratio - stage_start) / span, 0.0), 1.0), 3)


def ensure_user_tree_assignments(user):
    if not user or not getattr(user, "pk", None):
        return {}

    existing_assignments = list(
        UserGradeTreeAssignment.objects.filter(
            user=user,
            grade_level__in=TREE_ASSIGNMENT_GRADE_LEVELS,
        ).order_by("grade_level")
    )
    assignment_by_grade = {
        assignment.grade_level: assignment
        for assignment in existing_assignments
    }
    missing_grade_levels = [
        grade_level
        for grade_level in TREE_ASSIGNMENT_GRADE_LEVELS
        if grade_level not in assignment_by_grade
    ]
    if missing_grade_levels:
        used_tree_types = {
            assignment.tree_type
            for assignment in existing_assignments
        }
        available_tree_types = [
            identity["tree_type"]
            for identity in TREE_IDENTITY_POOL
            if identity["tree_type"] not in used_tree_types
        ]
        random.SystemRandom().shuffle(available_tree_types)
        new_assignments = [
            UserGradeTreeAssignment(user=user, grade_level=grade_level, tree_type=tree_type)
            for grade_level, tree_type in zip(missing_grade_levels, available_tree_types)
        ]
        if new_assignments:
            UserGradeTreeAssignment.objects.bulk_create(new_assignments, ignore_conflicts=True)
            existing_assignments = list(
                UserGradeTreeAssignment.objects.filter(
                    user=user,
                    grade_level__in=TREE_ASSIGNMENT_GRADE_LEVELS,
                ).order_by("grade_level")
            )
            assignment_by_grade = {
                assignment.grade_level: assignment
                for assignment in existing_assignments
            }

    return assignment_by_grade


def _tree_identity_for_grade(user, grade_obj):
    assignment = ensure_user_tree_assignments(user).get(grade_obj.level)
    identity = TREE_IDENTITY_BY_TYPE.get(
        assignment.tree_type if assignment else None,
        DEFAULT_TREE_IDENTITY,
    )
    return {
        "tree_type": identity["tree_type"],
        "tree_display_name": identity["display_name"],
        "palette_family": identity["palette_family"],
        "wind_state": identity["wind_state"],
    }


def _status_label_for_counts(completed_count, total_count):
    if total_count == 0:
        return "not_started"
    if completed_count >= total_count:
        return "completed"
    if completed_count > 0:
        return "in_progress"
    return "not_started"


def _grade_label(level):
    return Grade(level=level).__str__()


def get_grade_queryset_for_user(user):
    queryset = Grade.objects.order_by("level")
    levels = set(
        UserLessonProgress.objects.filter(user=user).values_list(
            "lesson__standard__domain__grade__level",
            flat=True,
        )
    )
    assigned_grade = getattr(user, "grade", None)
    if assigned_grade:
        levels.add(assigned_grade)
    levels.update(
        Grade.objects.filter(domains__isnull=False).values_list("level", flat=True)
    )

    levels = {level for level in levels if level is not None}
    if levels:
        matched = queryset.filter(level__in=levels).distinct()
        if matched.exists():
            return matched

    if assigned_grade:
        matched = queryset.filter(level=assigned_grade)
        if matched.exists():
            return matched

    return queryset.filter(domains__isnull=False).distinct()


def sync_domain_progress(user, domain):
    skillsets = SkillSet.objects.filter(related_standards__domain=domain).distinct()
    total_skillsets = skillsets.count()
    mastered_count = UserSkillProgress.objects.filter(
        user=user,
        skill_set__in=skillsets,
        is_mastered=True,
    ).count()
    percent_complete = round((mastered_count / total_skillsets) * 100, 1) if total_skillsets else 0.0

    progress, _ = UserProgress.objects.update_or_create(
        user=user,
        category=domain.slug,
        defaults={
            "percent_complete": percent_complete,
            "skills_mastered": mastered_count,
        },
    )
    growth_stage = _growth_stage_for_percent(progress.percent_complete)
    Plant.objects.update_or_create(
        user=user,
        category=domain.slug,
        defaults={"growth_stage": growth_stage},
    )

    return {
        "slug": domain.slug,
        "name": domain.name,
        "grade": str(domain.grade),
        "grade_level": domain.grade.level,
        "percent_complete": progress.percent_complete,
        "skills_mastered": progress.skills_mastered,
        "total_skillsets": total_skillsets,
        "growth_stage": growth_stage,
        "status_label": (
            "completed"
            if progress.percent_complete >= 100
            else "in_progress"
            if progress.percent_complete > 0
            else "not_started"
        ),
    }


def sync_all_progress(user):
    progress_rows = [sync_domain_progress(user, domain) for domain in get_domain_queryset_for_user(user)]
    health_score = round(
        sum(item["percent_complete"] for item in progress_rows) / len(progress_rows)
    ) if progress_rows else 0
    garden, _ = GardenState.objects.get_or_create(
        user=user,
        defaults={"health_score": health_score, "visual_theme": _theme_for_health_score(health_score)},
    )
    garden.health_score = health_score
    garden.visual_theme = _theme_for_health_score(health_score)
    garden.save(update_fields=["health_score", "visual_theme"])
    return progress_rows


def repair_tree_growth(user, grade_level=None):
    progress_rows = sync_all_progress(user)
    sync_badges(user, progress_rows)
    if grade_level is None:
        return build_dashboard_payload(user)
    return get_tree_detail_payload(user, grade_level)


def get_grade_tree_rows(user):
    grade_rows = []
    for grade_obj in get_grade_queryset_for_user(user):
        total_lessons = Lesson.objects.filter(standard__domain__grade=grade_obj).distinct().count()
        completed_lessons = UserLessonProgress.objects.filter(
            user=user,
            lesson__standard__domain__grade=grade_obj,
        ).distinct().count()
        percent_complete = round((completed_lessons / total_lessons) * 100, 1) if total_lessons else 0.0
        progress_ratio = round((completed_lessons / total_lessons), 3) if total_lessons else 0.0
        identity = _tree_identity_for_grade(user, grade_obj)
        growth_stage = _resolve_tree_growth_stage(completed_lessons, total_lessons)
        stage_progress = _resolve_stage_progress(progress_ratio, growth_stage)
        grade_rows.append({
            "grade_label": str(grade_obj),
            "grade_level": grade_obj.level,
            "completed_lessons": completed_lessons,
            "total_lessons": total_lessons,
            "percent_complete": percent_complete,
            "progress_ratio": progress_ratio,
            "tree_stage": growth_stage["key"],
            "stage_index": growth_stage["index"],
            "stage_progress": stage_progress,
            "stage_label": growth_stage["label"],
            "stage_description": growth_stage["description"],
            "bloom_state": growth_stage["bloom_state"],
            "bloom_label": growth_stage["bloom_label"],
            "wind_state": identity["wind_state"],
            "tree_type": identity["tree_type"],
            "tree_display_name": identity["tree_display_name"],
            "tree_art_key": f'{identity["tree_type"]}-{growth_stage["key"]}',
            "palette_family": identity["palette_family"],
            "status_label": _status_label_for_counts(completed_lessons, total_lessons),
            "interactive_target": reverse("gamification:tree-detail", args=[grade_obj.level]),
        })
    return grade_rows


def get_progress_sections(user, grade_trees=None):
    grade_trees = grade_trees or get_grade_tree_rows(user)
    sections = []
    for tree in grade_trees:
        grade_obj = Grade.objects.filter(level=tree["grade_level"]).first()
        items = []
        if grade_obj:
            for domain in Domain.objects.filter(grade=grade_obj).order_by("sort_order", "name"):
                total_lessons = Lesson.objects.filter(standard__domain=domain).distinct().count()
                completed_lessons = UserLessonProgress.objects.filter(
                    user=user,
                    lesson__standard__domain=domain,
                ).distinct().count()
                percent_complete = round((completed_lessons / total_lessons) * 100, 1) if total_lessons else 0.0
                items.append({
                    "label": domain.name,
                    "status_label": _status_label_for_counts(completed_lessons, total_lessons),
                    "completed_lessons": completed_lessons,
                    "total_lessons": total_lessons,
                    "percent_complete": percent_complete,
                })

        next_focus = next(
            (
                item["label"]
                for item in items
                if item["status_label"] != "completed"
            ),
            None,
        )
        summary_line = f'{tree["completed_lessons"]} of {tree["total_lessons"]} lessons completed'
        sections.append({
            "section_title": f'{tree["grade_label"]} path',
            "section_kind": "lesson_group",
            "grade_level": tree["grade_level"],
            "grade_label": tree["grade_label"],
            "summary_line": summary_line,
            "priority_hint": next_focus or "Complete more lessons to grow this tree.",
            "items": items,
        })
    return sections


def get_tree_detail_payload(user, grade_level):
    grade_obj = get_grade_queryset_for_user(user).filter(level=grade_level).first()
    if grade_obj is None:
        return None

    grade_tree = next(
        (item for item in get_grade_tree_rows(user) if item["grade_level"] == grade_level),
        None,
    )
    if grade_tree is None:
        return None

    progress_sections = get_progress_sections(user, [grade_tree])
    section = progress_sections[0] if progress_sections else {
        "items": [],
        "priority_hint": "Complete a lesson to begin growing this tree.",
        "summary_line": "No lessons completed yet.",
    }

    lesson_queryset = Lesson.objects.filter(
        standard__domain__grade=grade_obj,
    ).select_related("standard__domain").distinct()
    completed_lesson_ids = set(
        UserLessonProgress.objects.filter(
            user=user,
            lesson__in=lesson_queryset,
        ).values_list("lesson_id", flat=True)
    )

    milestones = []
    for item in section["items"]:
        milestones.append({
            "title": item["label"],
            "status_label": item["status_label"],
            "summary": f'{item["completed_lessons"]} of {item["total_lessons"]} lessons completed',
            "percent_complete": item["percent_complete"],
        })

    next_actions = []
    for lesson in lesson_queryset:
        if lesson.id in completed_lesson_ids:
            continue
        next_actions.append({
            "title": lesson.title,
            "domain_name": lesson.standard.domain.name,
            "url": reverse("core:grade_detail", args=[grade_obj.level]),
        })
        if len(next_actions) == 3:
            break

    if not next_actions:
        next_actions = [
            {
                "title": "Open practice for this learning path",
                "domain_name": grade_obj.__str__(),
                "url": reverse("practice:skillset_list"),
            },
            {
                "title": "Review available tests",
                "domain_name": grade_obj.__str__(),
                "url": reverse("assessments:list"),
            },
        ]

    headline = grade_tree["tree_display_name"]
    if grade_tree["completed_lessons"] == 0:
        progress_summary = f'{grade_tree["grade_label"]} has not started growing yet. Complete your first lesson to wake up the canopy.'
    elif grade_tree["percent_complete"] >= 100:
        progress_summary = f'{grade_tree["grade_label"]} is in full bloom with every linked lesson completed.'
    else:
        progress_summary = (
            f'{grade_tree["completed_lessons"]} of {grade_tree["total_lessons"]} lessons are complete, '
            f'and the tree is still growing.'
        )

    return {
        "grade_tree": grade_tree,
        "headline": headline,
        "progress_summary": progress_summary,
        "milestones": milestones,
        "next_actions": next_actions,
        "empty_state": "Your tree is ready to begin growing." if grade_tree["completed_lessons"] == 0 else "",
        "progress_section": section,
        "tree_hierarchy": _build_tree_hierarchy(user, grade_obj, grade_tree),
    }


def get_or_create_streak(user):
    streak, _ = LoginStreak.objects.get_or_create(user=user)
    return streak


def update_login_streak(user, today=None):
    today = today or date.today()
    streak = get_or_create_streak(user)

    if streak.last_login_day is None:
        streak.count = 1
    else:
        days_since = (today - streak.last_login_day).days
        if days_since == 1:
            streak.count += 1
        elif days_since > 1:
            streak.count = 1

    streak.last_login_day = today
    streak.save(update_fields=["count", "last_login_day"])
    return {
        "current_streak": streak.count,
        "longest_streak": streak.count,
    }


def sync_badges(user, progress_rows):
    streak = get_or_create_streak(user)
    if streak.count >= 7:
        Badge.objects.get_or_create(user=user, badge_type="streak_7")
    if streak.count >= 30:
        Badge.objects.get_or_create(user=user, badge_type="streak_30")
    if progress_rows and all(item["percent_complete"] >= 100 for item in progress_rows):
        Badge.objects.get_or_create(user=user, badge_type="all_skills_grade")
    return Badge.objects.filter(user=user).order_by("badge_type", "unlocked_on")


def build_dashboard_payload(user):
    progress_rows = sync_all_progress(user)
    grade_trees = get_grade_tree_rows(user)
    progress_sections = get_progress_sections(user, grade_trees)
    streak = get_or_create_streak(user)
    garden, _ = GardenState.objects.get_or_create(
        user=user,
        defaults={"health_score": 0, "visual_theme": "spring"},
    )
    badges = sync_badges(user, progress_rows)

    return {
        "streaks": {
            "current_streak": streak.count,
            "longest_streak": streak.count,
        },
        "badges": [
            {"badge_type": badge.badge_type, "unlocked_on": badge.unlocked_on}
            for badge in badges
        ],
        "garden": {
            "health_score": garden.health_score,
            "visual_theme": garden.visual_theme,
        },
        "categories": progress_rows,
        "grade_trees": grade_trees,
        "progress_sections": progress_sections,
        "summary": get_mastery_snapshot(user),
    }
