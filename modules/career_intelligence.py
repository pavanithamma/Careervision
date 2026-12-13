"""
AI Career Intelligence extensions:
- RIASEC personality & interest assessment
- Transparent feature-attribution explainability for career recommendations
- Counterfactual 'what-if' skill uplift simulator
- Side-by-side career comparison
"""

from __future__ import annotations

from typing import Any, Dict, List

from modules.career_recommender import load_career_roles, recommend_careers
from modules.skill_gap import analyze_skill_gap
from utils.skill_extractor import normalize_skill_list


RIASEC_QUESTIONS: List[Dict[str, Any]] = [
    {"id": "r1", "dimension": "Systems & Infra", "code": "SYS", "prompt": "I enjoy setting up Linux servers, Docker containers, networking, or debugging backend infrastructure."},
    {"id": "r2", "dimension": "Systems & Infra", "code": "SYS", "prompt": "I like automating CI/CD deployments, cloud services, and low-level system performance."},
    {"id": "i1", "dimension": "AI & Data Research", "code": "AI", "prompt": "I enjoy exploring datasets, training machine learning models, and analyzing why predictions succeed or fail."},
    {"id": "i2", "dimension": "AI & Data Research", "code": "AI", "prompt": "I like solving algorithmic problems, designing NLP/LLM pipelines, and experimenting with new models."},
    {"id": "a1", "dimension": "UI & Product Craft", "code": "UI", "prompt": "I enjoy building clean, responsive web interfaces (React/CSS) and interactive data visualizations."},
    {"id": "a2", "dimension": "UI & Product Craft", "code": "UI", "prompt": "I care about user experience, layout polish, and turning complex tools into intuitive apps."},
    {"id": "s1", "dimension": "Team & Tech Sharing", "code": "TEAM", "prompt": "I enjoy pair-programming, reviewing teammates' pull requests, and explaining technical solutions clearly."},
    {"id": "s2", "dimension": "Team & Tech Sharing", "code": "TEAM", "prompt": "I like writing clear documentation and demoing software architecture to classmates or stakeholders."},
    {"id": "e1", "dimension": "Product & Architecture", "code": "PROD", "prompt": "I like owning end-to-end feature delivery, choosing tech stacks, and shipping working products."},
    {"id": "e2", "dimension": "Product & Architecture", "code": "PROD", "prompt": "I enjoy connecting software/data engineering decisions to real user metrics and business impact."},
    {"id": "c1", "dimension": "Security & Reliability", "code": "SEC", "prompt": "I value clean SQL schemas, strict API validation, unit/integration testing, and reproducible pipelines."},
    {"id": "c2", "dimension": "Security & Reliability", "code": "SEC", "prompt": "I enjoy auditing code for security vulnerabilities, access control bugs, and data integrity."},
]

# Expected CS Work-Style & Domain fit per role id
ROLE_RIASEC_PROFILE: Dict[str, Dict[str, float]] = {
    "ml_engineer": {"AI & Data Research": 0.95, "Systems & Infra": 0.65, "Security & Reliability": 0.55},
    "data_scientist": {"AI & Data Research": 0.95, "UI & Product Craft": 0.55, "Team & Tech Sharing": 0.50},
    "data_analyst": {"Security & Reliability": 0.85, "AI & Data Research": 0.75, "Product & Architecture": 0.60},
    "backend_developer": {"AI & Data Research": 0.70, "Systems & Infra": 0.80, "Security & Reliability": 0.85},
    "fullstack_developer": {"UI & Product Craft": 0.85, "Product & Architecture": 0.70, "Systems & Infra": 0.65},
    "ai_nlp_engineer": {"AI & Data Research": 0.95, "Product & Architecture": 0.60, "Systems & Infra": 0.55},
    "cloud_devops_engineer": {"Systems & Infra": 0.95, "Security & Reliability": 0.85, "Product & Architecture": 0.55},
    "data_engineer": {"Security & Reliability": 0.90, "Systems & Infra": 0.80, "AI & Data Research": 0.70},
    "cybersecurity_analyst": {"Security & Reliability": 0.95, "Systems & Infra": 0.85, "AI & Data Research": 0.60},
    "frontend_developer": {"UI & Product Craft": 0.95, "Team & Tech Sharing": 0.65, "Product & Architecture": 0.60},
}


def score_riasec_responses(answers: Dict[str, int]) -> Dict[str, Any]:
    """
    Score 1-5 Likert responses into normalized 0-100 CS Work-Style & Domain scores.
    """
    buckets: Dict[str, List[int]] = {
        "Systems & Infra": [],
        "AI & Data Research": [],
        "UI & Product Craft": [],
        "Team & Tech Sharing": [],
        "Product & Architecture": [],
        "Security & Reliability": [],
    }
    for q in RIASEC_QUESTIONS:
        val = int(answers.get(q["id"], 3))
        val = max(1, min(5, val))
        buckets[q["dimension"]].append(val)

    scores: Dict[str, float] = {}
    for dim, vals in buckets.items():
        avg = sum(vals) / len(vals)
        scores[dim] = round(((avg - 1.0) / 4.0) * 100.0, 1)

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    top_profile = " / ".join(dim for dim, _ in ranked[:2])
    return {
        "scores": scores,
        "top_dimensions": [dim for dim, _ in ranked[:3]],
        "holland_code": top_profile,
    }


def compute_riasec_alignment(riasec_scores: Dict[str, float], role_id: str) -> float:
    """Compute 0-100 alignment between a student's RIASEC profile and a role."""
    if not riasec_scores:
        return 0.0
    weights = ROLE_RIASEC_PROFILE.get(role_id, {})
    if not weights:
        return 50.0
    total_w = sum(weights.values())
    weighted_sum = sum(riasec_scores.get(dim, 50.0) * w for dim, w in weights.items())
    return round(weighted_sum / total_w, 1) if total_w > 0 else 50.0


def recommend_careers_explainable(
    student_skills: List[str],
    demonstrated_skills: List[str],
    student_interests: List[str],
    riasec_scores: Dict[str, float] | None = None,
    top_n: int = 5,
) -> List[Dict[str, Any]]:
    """
    Recommend top career roles with transparent per-feature contribution attribution
    and evidence weighting (distinguishing claimed vs. demonstrated skills).
    """
    base_recs = recommend_careers(student_skills, student_interests, top_n=10)
    demo_set = set(normalize_skill_list(demonstrated_skills))
    riasec_scores = riasec_scores or {}

    enriched: List[Dict[str, Any]] = []
    for rec in base_recs:
        matched = rec["matching_skills"]
        demo_matches = [s for s in matched if s in demo_set]
        demo_bonus = round(min(8.0, (len(demo_matches) / max(1, len(matched))) * 8.0), 1) if matched else 0.0

        riasec_fit = compute_riasec_alignment(riasec_scores, rec["id"]) if riasec_scores else 0.0
        riasec_contrib = round(riasec_fit * 0.12, 1) if riasec_scores else 0.0

        # Re-normalize transparent contributions so scores stay in [0, 100]
        core_pts = round(
            (len(rec["matched_core"]) / max(1, len(rec["matched_core"]) + len(rec["missing_core"]))) * 50.0,
            1,
        )
        sec_total = len(rec["matched_secondary"]) + len(rec["missing_secondary"])
        sec_pts = round((len(rec["matched_secondary"]) / max(1, sec_total)) * 18.0, 1)
        interest_pts = round(min(10.0, len(rec["matched_interests"]) * 4.5), 1)
        tfidf_pts = round(rec["tfidf_similarity_pct"] * 0.12, 1)

        total_score = round(
            min(100.0, core_pts + sec_pts + interest_pts + tfidf_pts + demo_bonus + (riasec_contrib if riasec_scores else 0.0)),
            1,
        )

        feature_contributions = [
            {"feature": "Core Skill Coverage", "contribution": core_pts, "max": 50.0},
            {"feature": "Secondary Skill Coverage", "contribution": sec_pts, "max": 18.0},
            {"feature": "Verified Skill Evidence Bonus", "contribution": demo_bonus, "max": 8.0},
            {"feature": "TF-IDF Profile Similarity", "contribution": tfidf_pts, "max": 12.0},
            {"feature": "Stated Interest Match", "contribution": interest_pts, "max": 10.0},
        ]
        if riasec_scores:
            feature_contributions.append(
                {"feature": "CS Work-Style Alignment", "contribution": riasec_contrib, "max": 12.0}
            )

        rec_copy = dict(rec)
        rec_copy["match_score"] = total_score
        rec_copy["riasec_fit"] = riasec_fit
        rec_copy["demonstrated_matches"] = demo_matches
        rec_copy["feature_contributions"] = feature_contributions
        enriched.append(rec_copy)

    enriched.sort(key=lambda r: r["match_score"], reverse=True)
    return enriched[:top_n]


def compute_counterfactuals(
    student_skills: List[str],
    demonstrated_skills: List[str],
    student_interests: List[str],
    role_id: str,
    riasec_scores: Dict[str, float] | None = None,
) -> Dict[str, Any]:
    """
    Simulate how adding top missing skills improves compatibility for a target role.
    """
    all_before = recommend_careers_explainable(
        student_skills, demonstrated_skills, student_interests, riasec_scores, top_n=10
    )
    current = next((r for r in all_before if r["id"] == role_id), all_before[0])
    missing_priority = current["missing_core"] + current["missing_secondary"]

    scenarios: List[Dict[str, Any]] = []
    for k in (1, 2, 3):
        added = missing_priority[:k]
        if not added:
            continue
        sim_skills = list(set(student_skills) | set(added))
        after_all = recommend_careers_explainable(
            sim_skills, demonstrated_skills, student_interests, riasec_scores, top_n=10
        )
        after = next(r for r in after_all if r["id"] == role_id)
        scenarios.append(
            {
                "added_skills": added,
                "before_score": current["match_score"],
                "after_score": after["match_score"],
                "uplift": round(after["match_score"] - current["match_score"], 1),
            }
        )

    return {
        "role_id": current["id"],
        "role_title": current["title"],
        "current_score": current["match_score"],
        "scenarios": scenarios,
    }


def compare_careers(
    role_ids: List[str],
    student_skills: List[str],
    demonstrated_skills: List[str],
    student_interests: List[str],
    riasec_scores: Dict[str, float] | None = None,
) -> List[Dict[str, Any]]:
    """Return side-by-side comparison metrics for 2-3 selected career roles."""
    roles = {r["id"]: r for r in load_career_roles()}
    recs = {
        r["id"]: r
        for r in recommend_careers_explainable(
            student_skills, demonstrated_skills, student_interests, riasec_scores, top_n=10
        )
    }
    compared: List[Dict[str, Any]] = []
    for rid in role_ids[:3]:
        role = roles.get(rid)
        if not role:
            continue
        gap = analyze_skill_gap(student_skills, role)
        rec = recs.get(rid, {})
        compared.append(
            {
                "id": rid,
                "title": role["title"],
                "domain": role["domain"],
                "match_score": rec.get("match_score", gap["match_percentage"]),
                "core_met": f"{gap['core_match_count']}/{gap['core_total_count']}",
                "missing_core": gap["missing_core"],
                "missing_secondary": gap["missing_secondary"],
                "riasec_fit": rec.get("riasec_fit", 0.0),
                "matched_skills": gap["matched_core"] + gap["matched_secondary"],
            }
        )
    return compared
