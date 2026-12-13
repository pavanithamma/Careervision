"""
Career Recommendation module.

Uses a transparent, testable hybrid scoring method:
1. Weighted skill coverage (core skills weighted 2.0, secondary skills weighted 1.0).
2. Student interest alignment with role interest tags and domain.
3. Lexical TF-IDF cosine similarity between student skill/interest profile and role profile.

Note: This initial version intentionally uses transparent rule + TF-IDF similarity scoring
rather than claiming a trained supervised ML classifier without labeled placement data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from utils.skill_extractor import normalize_skill_list


DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "career_roles.json"


def load_career_roles(data_path: Path = DATA_PATH) -> List[Dict[str, Any]]:
    """Load career role definitions from the local JSON dataset."""
    if not data_path.exists():
        raise FileNotFoundError(f"Career roles dataset not found at {data_path}")
    with data_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    return payload.get("roles", [])


def recommend_careers(
    student_skills: List[str],
    student_interests: List[str] | None = None,
    top_n: int = 5,
    data_path: Path = DATA_PATH,
) -> List[Dict[str, Any]]:
    """
    Rank career roles for a student and explain each recommendation.

    Args:
        student_skills: List of skills extracted from resume or entered manually.
        student_interests: Optional list of student interest tags.
        top_n: Number of top roles to return (default 5).

    Returns:
        Sorted list of role recommendation dictionaries.
    """
    roles = load_career_roles(data_path)
    normalized_skills = set(normalize_skill_list(student_skills))
    interests = [i.strip() for i in (student_interests or []) if i.strip()]
    interest_lower = {i.lower() for i in interests}

    # Build TF-IDF similarity between student's profile text and each role description/skills
    student_profile_text = " ".join(sorted(normalized_skills) + interests).strip()
    role_texts = [
        " ".join(
            [role["title"], role["domain"], role["description"]]
            + role.get("core_skills", [])
            + role.get("secondary_skills", [])
            + role.get("interest_tags", [])
        )
        for role in roles
    ]

    tfidf_scores = [0.0] * len(roles)
    if student_profile_text:
        vectorizer = TfidfVectorizer(stop_words="english")
        matrix = vectorizer.fit_transform([student_profile_text] + role_texts)
        sims = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        tfidf_scores = [float(s) for s in sims]

    recommendations: List[Dict[str, Any]] = []
    for idx, role in enumerate(roles):
        core = role.get("core_skills", [])
        secondary = role.get("secondary_skills", [])

        matched_core = [s for s in core if s in normalized_skills]
        matched_secondary = [s for s in secondary if s in normalized_skills]
        missing_core = [s for s in core if s not in normalized_skills]
        missing_secondary = [s for s in secondary if s not in normalized_skills]

        total_weight = (2.0 * len(core)) + (1.0 * len(secondary))
        earned_weight = (2.0 * len(matched_core)) + (1.0 * len(matched_secondary))
        weighted_skill_score = (earned_weight / total_weight) if total_weight > 0 else 0.0

        role_interest_tags = {t.lower() for t in role.get("interest_tags", [])}
        role_interest_tags.add(role.get("domain", "").lower())
        matched_interests = [
            tag for tag in interests if tag.lower() in role_interest_tags
        ]
        interest_score = (
            min(1.0, len(matched_interests) / max(1, len(interests)))
            if interests
            else 0.0
        )

        # Transparent linear blend: 70% weighted skill match, 15% interest match, 15% TF-IDF text similarity
        if interests:
            combined = (0.70 * weighted_skill_score) + (0.15 * interest_score) + (0.15 * tfidf_scores[idx])
        else:
            combined = (0.82 * weighted_skill_score) + (0.18 * tfidf_scores[idx])

        match_percentage = round(min(100.0, combined * 100.0), 1)

        reasons: List[str] = []
        if matched_core:
            reasons.append(
                f"Matches {len(matched_core)}/{len(core)} core skills ({', '.join(matched_core[:4])}"
                + ("..." if len(matched_core) > 4 else "")
                + ")"
            )
        else:
            reasons.append("No core skills matched yet — strong upskilling opportunity")

        if matched_secondary:
            reasons.append(f"Bonus alignment in {', '.join(matched_secondary[:3])}")
        if matched_interests:
            reasons.append(f"Aligns with your stated interest in {', '.join(matched_interests)}")
        if missing_core:
            reasons.append(f"Key next skills to add: {', '.join(missing_core[:3])}")

        recommendations.append(
            {
                "id": role["id"],
                "title": role["title"],
                "domain": role["domain"],
                "description": role["description"],
                "match_score": match_percentage,
                "weighted_skill_pct": round(weighted_skill_score * 100.0, 1),
                "tfidf_similarity_pct": round(tfidf_scores[idx] * 100.0, 1),
                "matching_skills": matched_core + matched_secondary,
                "matched_core": matched_core,
                "matched_secondary": matched_secondary,
                "missing_skills": missing_core + missing_secondary,
                "missing_core": missing_core,
                "missing_secondary": missing_secondary,
                "matched_interests": matched_interests,
                "explanation": " • ".join(reasons),
            }
        )

    recommendations.sort(key=lambda r: (r["match_score"], len(r["matched_core"])), reverse=True)
    return recommendations[:top_n]
