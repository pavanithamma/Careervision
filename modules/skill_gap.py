"""
Skill Gap Analyzer module.

Compares student's existing skills against a selected target career role,
categorizes matched and missing skills, computes match percentages, and
prioritizes gaps into actionable tiers.
"""

from __future__ import annotations

from typing import Any, Dict, List

from utils.skill_extractor import get_skill_category_map, normalize_skill_list


def analyze_skill_gap(student_skills: List[str], role: Dict[str, Any]) -> Dict[str, Any]:
    """
    Produce a structured skill gap analysis for a target career role.

    Args:
        student_skills: Skills detected from resume or selected by the student.
        role: Role definition dictionary from career_roles.json.

    Returns:
        Dictionary containing match percentages, categorized skills, and prioritized gaps.
    """
    normalized = set(normalize_skill_list(student_skills))
    category_map = get_skill_category_map()

    core_skills: List[str] = role.get("core_skills", [])
    secondary_skills: List[str] = role.get("secondary_skills", [])
    all_required = core_skills + [s for s in secondary_skills if s not in core_skills]

    matched_core = [s for s in core_skills if s in normalized]
    matched_secondary = [s for s in secondary_skills if s in normalized]
    missing_core = [s for s in core_skills if s not in normalized]
    missing_secondary = [s for s in secondary_skills if s not in normalized]

    matched_all = matched_core + matched_secondary
    missing_all = missing_core + missing_secondary

    unweighted_pct = (
        round((len(matched_all) / len(all_required)) * 100.0, 1) if all_required else 0.0
    )

    total_weight = (2.0 * len(core_skills)) + (1.0 * len(secondary_skills))
    earned_weight = (2.0 * len(matched_core)) + (1.0 * len(matched_secondary))
    weighted_pct = round((earned_weight / total_weight) * 100.0, 1) if total_weight > 0 else 0.0

    # Categorize matched and missing skills
    categorized_existing: Dict[str, List[str]] = {}
    for skill in matched_all:
        cat = category_map.get(skill, "Other")
        categorized_existing.setdefault(cat, []).append(skill)

    categorized_missing: Dict[str, List[str]] = {}
    for skill in missing_all:
        cat = category_map.get(skill, "Other")
        categorized_missing.setdefault(cat, []).append(skill)

    prioritized_gaps: List[Dict[str, str]] = []
    for skill in missing_core:
        prioritized_gaps.append(
            {
                "skill": skill,
                "priority": "High (Core)",
                "category": category_map.get(skill, "Other"),
                "reason": f"Essential foundational requirement for {role['title']}.",
            }
        )
    for skill in missing_secondary:
        prioritized_gaps.append(
            {
                "skill": skill,
                "priority": "Medium (Recommended)",
                "category": category_map.get(skill, "Other"),
                "reason": f"Strengthens competitiveness and production readiness for {role['title']}.",
            }
        )

    # Extra skills the student has beyond this specific role
    extra_skills = sorted(s for s in normalized if s not in set(all_required))

    return {
        "role_id": role["id"],
        "role_title": role["title"],
        "match_percentage": weighted_pct,
        "coverage_percentage": unweighted_pct,
        "core_match_count": len(matched_core),
        "core_total_count": len(core_skills),
        "matched_core": matched_core,
        "matched_secondary": matched_secondary,
        "missing_core": missing_core,
        "missing_secondary": missing_secondary,
        "categorized_existing": categorized_existing,
        "categorized_missing": categorized_missing,
        "prioritized_gaps": prioritized_gaps,
        "extra_skills": extra_skills,
    }
