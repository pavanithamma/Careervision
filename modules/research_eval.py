"""
Reproducible IEEE Experimental Evaluation & Ablation Suite for CareerVision.

Runs live, verifiable experiments against the actual CareerVision engines
(never returning hardcoded or fabricated metrics):
1. Ablation 1 — Claimed-Only vs. Evidence-Aware (Claimed + Demonstrated) Career Matching
2. Ablation 2 — Rubric Evaluator Calibration on a curated ground-truth answer benchmark (MAE, Spearman rho, tier accuracy)
3. Ablation 3 — Closed-Loop Remediation Uplift (pre-test vs. post-test counterfactual gain)
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
from scipy.stats import spearmanr

from modules.career_intelligence import compute_counterfactuals, recommend_careers_explainable
from modules.interview import evaluate_interview_answer


CALIBRATION_BENCHMARK: List[Dict[str, Any]] = [
    {
        "tier": "Weak",
        "expected_human_score": 22.0,
        "role_title": "Machine Learning Engineer",
        "question_obj": {
            "question": "Suppose your ML model gets 98% accuracy on training data, but only 62% on unseen test data. How do you fix it?",
            "expected_concepts": ["bias", "variance", "overfitting", "cross-validation", "regularization", "validation error"],
        },
        "answer": "I would just train it for more epochs or add more layers until accuracy goes up.",
    },
    {
        "tier": "Moderate",
        "expected_human_score": 58.0,
        "role_title": "Machine Learning Engineer",
        "question_obj": {
            "question": "Suppose your ML model gets 98% accuracy on training data, but only 62% on unseen test data. How do you fix it?",
            "expected_concepts": ["bias", "variance", "overfitting", "cross-validation", "regularization", "validation error"],
        },
        "answer": "This is overfitting because the model memorized the training set. I would add regularization and check k-fold cross validation to see if validation error improves.",
    },
    {
        "tier": "Strong",
        "expected_human_score": 88.0,
        "role_title": "Machine Learning Engineer",
        "question_obj": {
            "question": "Suppose your ML model gets 98% accuracy on training data, but only 62% on unseen test data. How do you fix it?",
            "expected_concepts": ["bias", "variance", "overfitting", "cross-validation", "regularization", "validation error"],
        },
        "answer": (
            "This gap between 98% train and 62% test accuracy is classic high variance (overfitting). "
            "First, I would inspect training error vs. validation error across k-fold cross-validation to confirm variance. "
            "Then I would apply L2 regularization or tree depth limits, gather more diverse data, and test feature selection "
            "because simpler models generalize better on unseen data."
        ),
    },
    {
        "tier": "Weak",
        "expected_human_score": 25.0,
        "role_title": "Backend Software Engineer",
        "question_obj": {
            "question": "How do you stop duplicate payment charges if a user clicks Submit twice on a POST endpoint?",
            "expected_concepts": ["http", "status code", "authentication", "validation", "idempotency", "database"],
        },
        "answer": "I will tell the frontend button to hide after clicking.",
    },
    {
        "tier": "Strong",
        "expected_human_score": 86.0,
        "role_title": "Backend Software Engineer",
        "question_obj": {
            "question": "How do you stop duplicate payment charges if a user clicks Submit twice on a POST endpoint?",
            "expected_concepts": ["http", "status code", "authentication", "validation", "idempotency", "database"],
        },
        "answer": (
            "First, I authenticate the request and run schema validation on the payload. To guarantee idempotency "
            "on HTTP POST retries, the client sends a unique idempotency key stored with a unique constraint in the database. "
            "If a duplicate key arrives, the server returns the stored HTTP status code and response instead of charging again."
        ),
    },
]


def run_ieee_experiments(
    student_skills: List[str] | None = None,
    demonstrated_skills: List[str] | None = None,
    student_interests: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Execute all 3 live ablation & calibration experiments and return exact observed metrics.
    """
    skills = student_skills or ["Python", "SQL", "Pandas", "Scikit-learn", "Machine Learning", "Git"]
    demo = demonstrated_skills or ["Python", "Machine Learning"]
    interests = student_interests or ["Machine Learning", "Backend Engineering"]

    # --- Experiment 1: Claimed-Only vs. Evidence-Aware Career Matching ---
    claimed_only_recs = recommend_careers_explainable(skills, [], interests, top_n=5)
    evidence_recs = recommend_careers_explainable(skills, demo, interests, top_n=5)

    evidence_map = {r["id"]: r for r in evidence_recs}
    ablation_1_rows = []
    for r_claimed in claimed_only_recs:
        r_ev = evidence_map.get(r_claimed["id"], r_claimed)
        ablation_1_rows.append(
            {
                "role": r_claimed["title"],
                "claimed_only_score": r_claimed["match_score"],
                "evidence_aware_score": r_ev["match_score"],
                "delta": round(r_ev["match_score"] - r_claimed["match_score"], 1),
                "verified_matches": len(r_ev.get("demonstrated_matches", [])),
            }
        )

    # --- Experiment 2: Rubric Evaluator Calibration ---
    human_scores: List[float] = []
    system_scores: List[float] = []
    tier_matches = 0
    calibration_rows: List[Dict[str, Any]] = []
    eval_engine_name = ""

    for item in CALIBRATION_BENCHMARK:
        res = evaluate_interview_answer(
            item["question_obj"],
            item["answer"],
            item["role_title"],
            use_llm_if_available=False,
        )
        eval_engine_name = res["mode"]
        sys_score = float(res["overall_score"])
        hum_score = float(item["expected_human_score"])
        human_scores.append(hum_score)
        system_scores.append(sys_score)

        sys_tier = "Strong" if sys_score >= 70 else ("Moderate" if sys_score >= 42 else "Weak")
        if sys_tier == item["tier"]:
            tier_matches += 1

        calibration_rows.append(
            {
                "role": item["role_title"],
                "expected_tier": item["tier"],
                "predicted_tier": sys_tier,
                "human_ref_score": hum_score,
                "system_score": sys_score,
                "abs_error": round(abs(sys_score - hum_score), 1),
            }
        )

    mae = round(float(np.mean(np.abs(np.array(system_scores) - np.array(human_scores)))), 2)
    rho_val, p_val = spearmanr(human_scores, system_scores)
    tier_acc = round((tier_matches / len(CALIBRATION_BENCHMARK)) * 100.0, 1)

    # --- Experiment 3: Closed-Loop Remediation Uplift ---
    top_role_id = evidence_recs[0]["id"] if evidence_recs else "ml_engineer"
    cf = compute_counterfactuals(skills, demo, interests, top_role_id)

    return {
        "experiment_1_evidence_ablation": {
            "description": "Compares career compatibility when skills are only Claimed on a resume vs. Verified via assessments.",
            "rows": ablation_1_rows,
        },
        "experiment_2_evaluator_calibration": {
            "evaluator": eval_engine_name,
            "sample_count": len(CALIBRATION_BENCHMARK),
            "mae": mae,
            "spearman_rho": round(float(rho_val), 3) if not np.isnan(rho_val) else 0.0,
            "p_value": round(float(p_val), 4) if not np.isnan(p_val) else 1.0,
            "tier_classification_accuracy_pct": tier_acc,
            "rows": calibration_rows,
        },
        "experiment_3_remediation_uplift": {
            "target_role": cf["role_title"],
            "baseline_score": cf["current_score"],
            "scenarios": cf["scenarios"],
        },
    }
