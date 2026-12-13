"""
Personalized Learning Roadmap module.

Generates beginner, intermediate, and advanced learning recommendations
prioritized around the student's missing skills for a chosen career role,
plus weekly study plan grouping and persistent progress tracking.
"""

from __future__ import annotations

from typing import Any, Dict, List

from utils.skill_extractor import normalize_skill_list


def generate_learning_roadmap(
    student_skills: List[str],
    role: Dict[str, Any],
    progress_map: Dict[str, bool] | None = None,
) -> Dict[str, Any]:
    """
    Build a staged (beginner, intermediate, advanced) learning roadmap and weekly plan.
    """
    known = set(normalize_skill_list(student_skills))
    core_set = set(role.get("core_skills", []))
    resources = role.get("learning_resources", {})
    progress_map = progress_map or {}

    roadmap: Dict[str, List[Dict[str, Any]]] = {
        "beginner": [],
        "intermediate": [],
        "advanced": [],
    }
    covered_missing_skills: set[str] = set()

    for stage in ("beginner", "intermediate", "advanced"):
        stage_items = resources.get(stage, [])
        enriched: List[Dict[str, Any]] = []
        for item in stage_items:
            target_skills = item.get("skills", [])
            missing_targets = [s for s in target_skills if s not in known]
            covered_missing_skills.update(missing_targets)
            is_completed_skill = len(missing_targets) == 0
            checked_done = bool(progress_map.get(item["title"], False))
            touches_core = any(s in core_set for s in missing_targets)

            enriched.append(
                {
                    "title": item["title"],
                    "type": item.get("type", "Course"),
                    "skills": target_skills,
                    "missing_targets": missing_targets,
                    "status": "Completed" if checked_done else ("Mastered / Review" if is_completed_skill else "Recommended"),
                    "completed": checked_done,
                    "priority_rank": 0 if touches_core else (1 if missing_targets else 2),
                }
            )
        enriched.sort(key=lambda x: x["priority_rank"])
        roadmap[stage] = enriched

    all_required = role.get("core_skills", []) + role.get("secondary_skills", [])
    uncovered_missing = [
        s for s in all_required if s not in known and s not in covered_missing_skills
    ]
    for skill in uncovered_missing:
        is_core = skill in core_set
        target_stage = "beginner" if is_core else "intermediate"
        title = f"Hands-On Practice & Mini-Project: {skill}"
        checked_done = bool(progress_map.get(title, False))
        roadmap[target_stage].append(
            {
                "title": title,
                "type": "Project",
                "skills": [skill],
                "missing_targets": [skill],
                "status": "Completed" if checked_done else "Recommended",
                "completed": checked_done,
                "priority_rank": 0 if is_core else 1,
            }
        )

    # Build a complete 4-week structured study schedule across all 4 weeks
    pending_items = [
        {**item, "stage": stage.title()}
        for stage in ("beginner", "intermediate", "advanced")
        for item in roadmap[stage]
        if not item["completed"] and item["missing_targets"]
    ]
    # Fallback to all uncompleted items if all missing skills were already covered
    if len(pending_items) < 4:
        seen_titles = {it["title"] for it in pending_items}
        for stage in ("beginner", "intermediate", "advanced"):
            for item in roadmap[stage]:
                if not item["completed"] and item["title"] not in seen_titles:
                    pending_items.append({**item, "stage": stage.title()})
                    seen_titles.add(item["title"])

    buckets: List[List[Dict[str, Any]]] = [[], [], [], []]
    for idx, item in enumerate(pending_items):
        if len(pending_items) >= 4:
            week_idx = min(3, (idx * 4) // len(pending_items))
        else:
            week_idx = idx
        buckets[week_idx].append(item)

    reinforcement_tasks = [
        ("Skill Verification Quiz", "Complete skill verification quizzes in Module 02 to upgrade Claimed skills to Demonstrated."),
        ("DSA & Technical Coding", "Solve 2 role-aligned DSA challenges in the Module 06 Coding Arena."),
        ("Mock AI Interview", "Complete an Assessment or Live Adaptive interview in Module 04 for this role."),
        ("Portfolio & Final Review", f"Review {role['title']} capstone project architecture and reassess readiness."),
    ]

    weekly_plan: List[Dict[str, Any]] = []
    for week_num in range(1, 5):
        slice_items = buckets[week_num - 1]
        if slice_items:
            focus_skills = sorted({sk for it in slice_items for sk in (it["missing_targets"] or it["skills"])})[:4]
            weekly_plan.append(
                {
                    "week": f"Week {week_num}",
                    "focus": ", ".join(focus_skills) if focus_skills else role["title"],
                    "tasks": [it["title"] for it in slice_items],
                }
            )
        else:
            label, task_desc = reinforcement_tasks[week_num - 1]
            weekly_plan.append(
                {
                    "week": f"Week {week_num}",
                    "focus": label,
                    "tasks": [task_desc],
                }
            )

    return {
        "beginner": roadmap["beginner"],
        "intermediate": roadmap["intermediate"],
        "advanced": roadmap["advanced"],
        "weekly_plan": weekly_plan,
    }
