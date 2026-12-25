"""
Reproducible IEEE Research Benchmark Suite for CareerVision.

Executes four empirical experiments directly against CareerVision's implemented
engines and saves exact results to `docs/ieee_benchmark_results.json`:
  - Experiment A: Career Recommendation Baselines & Evidence-Aware Ablation (N=24 profiles)
  - Experiment B: Interview Answer Evaluation Calibration (N=18 multi-role responses)
  - Experiment C: Counterfactual Remediation Uplift & Skill Verification Lifecycle (10 roles)
  - Experiment D: Sandbox Security Audit, DSA Execution & Multi-User Concurrency Benchmark
"""

from __future__ import annotations

import importlib.util
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from dotenv import load_dotenv
from scipy.stats import pearsonr, spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

load_dotenv(ROOT / ".env")

from modules.career_intelligence import (
    ROLE_RIASEC_PROFILE,
    compute_counterfactuals,
    compute_riasec_alignment,
    recommend_careers_explainable,
)
from modules.career_recommender import load_career_roles
from modules.coding_arena import execute_dsa_code, get_sandbox_info
from modules.interview import evaluate_interview_answer
from modules.skill_intelligence import grade_skill_quiz, load_skill_quizzes
from utils.llm_client import has_configured_llm
from utils.skill_extractor import normalize_skill_list


# ---------------------------------------------------------------------------
# Ranking / IR metrics
# ---------------------------------------------------------------------------
def _dcg_at_k(relevances: List[int], k: int) -> float:
    return sum((2 ** rel - 1) / math.log2(idx + 2) for idx, rel in enumerate(relevances[:k]))


def _compute_ranking_metrics(
    ranked_lists: List[List[str]],
    ground_truths: List[Dict[str, Any]],
) -> Dict[str, float]:
    p1_hits = 0
    hit3 = 0
    mrr_sum = 0.0
    ndcg5_sum = 0.0

    for ranked, gt in zip(ranked_lists, ground_truths):
        primary = gt["primary"]
        secondary = gt.get("secondary")
        if ranked and ranked[0] == primary:
            p1_hits += 1
        if primary in ranked[:3]:
            hit3 += 1

        rr = 0.0
        for idx, rid in enumerate(ranked[:5]):
            if rid == primary:
                rr = 1.0 / (idx + 1)
                break
        mrr_sum += rr

        rels = []
        for rid in ranked[:5]:
            if rid == primary:
                rels.append(2)
            elif secondary and rid == secondary:
                rels.append(1)
            else:
                rels.append(0)
        ideal = [2, 1, 0, 0, 0] if secondary else [2, 0, 0, 0, 0]
        idcg = _dcg_at_k(ideal, 5)
        ndcg5_sum += (_dcg_at_k(rels, 5) / idcg) if idcg > 0 else 0.0

    n = len(ground_truths)
    return {
        "precision_at_1": round(p1_hits / n, 4),
        "hit_at_3": round(hit3 / n, 4),
        "mrr_at_5": round(mrr_sum / n, 4),
        "ndcg_at_5": round(ndcg5_sum / n, 4),
    }


# ---------------------------------------------------------------------------
# Experiment A: Career Recommendation Baselines & Evidence-Aware Ablation
# ---------------------------------------------------------------------------
def _cs_ws(r: float, i: float, a: float, s: float, e: float, c: float) -> Dict[str, float]:
    """Map R/I/A/S/E/C scores to CareerVision's 6 CS Work-Style dimension names."""
    return {
        "Systems & Infra": r,
        "AI & Data Research": i,
        "UI & Product Craft": a,
        "Team & Tech Sharing": s,
        "Product & Architecture": e,
        "Security & Reliability": c,
    }


def _build_career_benchmark_profiles() -> List[Dict[str, Any]]:
    """
    24 diverse CS student profiles spanning:
    - 10 graduating CS candidates (1 per target role)
    - 6 cold-start / early-year CS novices (minimal technical skills, strong interests + work-style)
    - 4 cross-disciplinary / boundary candidates (primary + secondary valid roles)
    - 4 evidence-disambiguation twins (identical claimed skills; verified skills break the tie)
    """
    return [
        # --- 10 Graduating CS Profiles (1 per role) ---
        {
            "id": "GRAD-01",
            "cohort": "Graduating",
            "skills": ["Python", "Scikit-learn", "Machine Learning", "SQL", "Pandas", "Docker", "PyTorch"],
            "demonstrated": ["Python", "Scikit-learn", "Machine Learning"],
            "interests": ["Machine Learning", "Artificial Intelligence", "MLOps"],
            "riasec": _cs_ws(72, 85, 40, 45, 55, 68),
            "primary": "ml_engineer",
            "secondary": "data_scientist",
        },
        {
            "id": "GRAD-02",
            "cohort": "Graduating",
            "skills": ["Python", "SQL", "Pandas", "NumPy", "Statistics", "Machine Learning", "Matplotlib"],
            "demonstrated": ["Python", "SQL", "Pandas", "Statistics"],
            "interests": ["Data Science", "Data Analytics", "Statistics"],
            "riasec": _cs_ws(45, 92, 55, 65, 55, 70),
            "primary": "data_scientist",
            "secondary": "ml_engineer",
        },
        {
            "id": "GRAD-03",
            "cohort": "Graduating",
            "skills": ["SQL", "Excel", "Pandas", "Data Visualization", "Tableau", "Power BI", "Statistics"],
            "demonstrated": ["SQL", "Excel", "Data Visualization"],
            "interests": ["Data Analytics", "Business Intelligence", "Data Visualization"],
            "riasec": _cs_ws(35, 72, 60, 72, 68, 85),
            "primary": "data_analyst",
            "secondary": "data_scientist",
        },
        {
            "id": "GRAD-04",
            "cohort": "Graduating",
            "skills": ["Python", "SQL", "REST API", "Git", "Data Structures", "Algorithms", "FastAPI", "PostgreSQL"],
            "demonstrated": ["Python", "SQL", "REST API", "Algorithms"],
            "interests": ["Backend Engineering", "Software Engineering", "System Design"],
            "riasec": _cs_ws(75, 72, 42, 48, 55, 78),
            "primary": "backend_developer",
            "secondary": "fullstack_developer",
        },
        {
            "id": "GRAD-05",
            "cohort": "Graduating",
            "skills": ["JavaScript", "HTML", "CSS", "Python", "SQL", "REST API", "Git", "React", "Node.js"],
            "demonstrated": ["JavaScript", "React", "REST API"],
            "interests": ["Web Development", "Full Stack", "Software Engineering"],
            "riasec": _cs_ws(55, 64, 76, 62, 68, 62),
            "primary": "fullstack_developer",
            "secondary": "frontend_developer",
        },
        {
            "id": "GRAD-06",
            "cohort": "Graduating",
            "skills": ["Python", "NLP", "Machine Learning", "PyTorch", "Deep Learning", "REST API", "RAG", "Hugging Face"],
            "demonstrated": ["NLP", "PyTorch", "RAG"],
            "interests": ["Artificial Intelligence", "NLP", "Generative AI"],
            "riasec": _cs_ws(52, 94, 62, 55, 55, 60),
            "primary": "ai_nlp_engineer",
            "secondary": "ml_engineer",
        },
        {
            "id": "GRAD-07",
            "cohort": "Graduating",
            "skills": ["Linux", "Git", "Docker", "CI/CD", "AWS", "Python", "Kubernetes", "Terraform"],
            "demonstrated": ["Linux", "Docker", "CI/CD"],
            "interests": ["Cloud Computing", "DevOps", "Infrastructure"],
            "riasec": _cs_ws(90, 62, 30, 42, 52, 88),
            "primary": "cloud_devops_engineer",
            "secondary": "backend_developer",
        },
        {
            "id": "GRAD-08",
            "cohort": "Graduating",
            "skills": ["Python", "SQL", "ETL", "Pandas", "Data Modeling", "Git", "Apache Spark", "Airflow"],
            "demonstrated": ["SQL", "ETL", "Data Modeling"],
            "interests": ["Data Engineering", "Data Analytics", "Cloud Computing"],
            "riasec": _cs_ws(78, 72, 35, 40, 45, 86),
            "primary": "data_engineer",
            "secondary": "data_scientist",
        },
        {
            "id": "GRAD-09",
            "cohort": "Graduating",
            "skills": ["Networking", "Linux", "Cybersecurity", "Python", "Risk Assessment", "OWASP", "Wireshark"],
            "demonstrated": ["Networking", "Linux", "OWASP"],
            "interests": ["Cybersecurity", "Networking", "Linux"],
            "riasec": _cs_ws(76, 80, 30, 46, 50, 92),
            "primary": "cybersecurity_analyst",
            "secondary": "cloud_devops_engineer",
        },
        {
            "id": "GRAD-10",
            "cohort": "Graduating",
            "skills": ["JavaScript", "HTML", "CSS", "React", "Git", "TypeScript", "Tailwind CSS", "Figma"],
            "demonstrated": ["JavaScript", "HTML", "CSS", "React"],
            "interests": ["Frontend", "Web Development", "UI/UX"],
            "riasec": _cs_ws(35, 54, 95, 66, 65, 55),
            "primary": "frontend_developer",
            "secondary": "fullstack_developer",
        },
        # --- 6 Cold-Start / 1st-Year CS Students (few skills, rely on work-style + interests) ---
        {
            "id": "COLD-01",
            "cohort": "Cold-Start",
            "skills": ["HTML", "CSS"],
            "demonstrated": [],
            "interests": ["Frontend", "UI/UX", "Web Development"],
            "riasec": _cs_ws(30, 52, 94, 68, 62, 50),
            "primary": "frontend_developer",
            "secondary": "fullstack_developer",
        },
        {
            "id": "COLD-02",
            "cohort": "Cold-Start",
            "skills": ["Linux"],
            "demonstrated": [],
            "interests": ["Cybersecurity", "Networking"],
            "riasec": _cs_ws(75, 80, 25, 42, 48, 94),
            "primary": "cybersecurity_analyst",
            "secondary": "cloud_devops_engineer",
        },
        {
            "id": "COLD-03",
            "cohort": "Cold-Start",
            "skills": ["Python"],
            "demonstrated": [],
            "interests": ["NLP", "Generative AI", "Artificial Intelligence"],
            "riasec": _cs_ws(48, 94, 64, 54, 56, 58),
            "primary": "ai_nlp_engineer",
            "secondary": "ml_engineer",
        },
        {
            "id": "COLD-04",
            "cohort": "Cold-Start",
            "skills": ["Excel"],
            "demonstrated": [],
            "interests": ["Business Intelligence", "Data Visualization", "Data Analytics"],
            "riasec": _cs_ws(35, 70, 58, 72, 68, 86),
            "primary": "data_analyst",
            "secondary": "data_scientist",
        },
        {
            "id": "COLD-05",
            "cohort": "Cold-Start",
            "skills": ["Git", "Linux"],
            "demonstrated": [],
            "interests": ["DevOps", "Cloud Computing", "Automation"],
            "riasec": _cs_ws(90, 60, 28, 40, 50, 88),
            "primary": "cloud_devops_engineer",
            "secondary": "backend_developer",
        },
        {
            "id": "COLD-06",
            "cohort": "Cold-Start",
            "skills": ["Python", "Data Structures"],
            "demonstrated": [],
            "interests": ["Backend Engineering", "System Design", "APIs"],
            "riasec": _cs_ws(74, 70, 40, 48, 55, 78),
            "primary": "backend_developer",
            "secondary": "fullstack_developer",
        },
        # --- 4 Boundary / Cross-Disciplinary Profiles ---
        {
            "id": "MIX-01",
            "cohort": "Boundary",
            "skills": ["Python", "SQL", "Pandas", "Machine Learning", "Scikit-learn", "Statistics", "Tableau"],
            "demonstrated": ["SQL", "Statistics", "Pandas"],
            "interests": ["Data Science", "Machine Learning", "Data Analytics"],
            "riasec": _cs_ws(48, 90, 52, 66, 56, 72),
            "primary": "data_scientist",
            "secondary": "ml_engineer",
        },
        {
            "id": "MIX-02",
            "cohort": "Boundary",
            "skills": ["Python", "SQL", "ETL", "PostgreSQL", "Docker", "Git", "Pandas"],
            "demonstrated": ["ETL", "SQL", "PostgreSQL"],
            "interests": ["Data Engineering", "Backend Engineering"],
            "riasec": _cs_ws(78, 72, 34, 40, 45, 85),
            "primary": "data_engineer",
            "secondary": "backend_developer",
        },
        {
            "id": "MIX-03",
            "cohort": "Boundary",
            "skills": ["JavaScript", "HTML", "CSS", "React", "Python", "REST API", "Git", "SQL"],
            "demonstrated": ["Python", "REST API", "SQL", "JavaScript"],
            "interests": ["Full Stack", "Web Development", "Software Engineering"],
            "riasec": _cs_ws(55, 66, 75, 62, 68, 62),
            "primary": "fullstack_developer",
            "secondary": "backend_developer",
        },
        {
            "id": "MIX-04",
            "cohort": "Boundary",
            "skills": ["Python", "NLP", "PyTorch", "Machine Learning", "Scikit-learn", "Deep Learning", "Docker"],
            "demonstrated": ["NLP", "PyTorch", "Deep Learning"],
            "interests": ["NLP", "Artificial Intelligence", "Machine Learning"],
            "riasec": _cs_ws(54, 92, 62, 54, 54, 62),
            "primary": "ai_nlp_engineer",
            "secondary": "ml_engineer",
        },
        # --- 4 Evidence-Disambiguation Twin Profiles (identical claimed skills; verification flips tie) ---
        {
            "id": "EVD-01A",
            "cohort": "Evidence-Disambig",
            "skills": ["Python", "SQL", "REST API", "Git", "Scikit-learn", "Machine Learning", "Data Structures", "Algorithms"],
            "demonstrated": ["Scikit-learn", "Machine Learning", "Python"],
            "interests": ["Machine Learning", "Backend Engineering"],
            "riasec": _cs_ws(72, 80, 42, 46, 55, 72),
            "primary": "ml_engineer",
            "secondary": "backend_developer",
        },
        {
            "id": "EVD-01B",
            "cohort": "Evidence-Disambig",
            "skills": ["Python", "SQL", "REST API", "Git", "Scikit-learn", "Machine Learning", "Data Structures", "Algorithms"],
            "demonstrated": ["REST API", "Data Structures", "Algorithms", "SQL"],
            "interests": ["Machine Learning", "Backend Engineering"],
            "riasec": _cs_ws(72, 80, 42, 46, 55, 72),
            "primary": "backend_developer",
            "secondary": "ml_engineer",
        },
        {
            "id": "EVD-02A",
            "cohort": "Evidence-Disambig",
            "skills": ["Python", "SQL", "Linux", "Docker", "Git", "Networking", "Cybersecurity", "CI/CD"],
            "demonstrated": ["Cybersecurity", "Networking", "Linux"],
            "interests": ["Cloud Computing", "Cybersecurity"],
            "riasec": _cs_ws(82, 72, 30, 44, 50, 90),
            "primary": "cybersecurity_analyst",
            "secondary": "cloud_devops_engineer",
        },
        {
            "id": "EVD-02B",
            "cohort": "Evidence-Disambig",
            "skills": ["Python", "SQL", "Linux", "Docker", "Git", "Networking", "Cybersecurity", "CI/CD"],
            "demonstrated": ["Docker", "CI/CD", "Linux", "Git"],
            "interests": ["Cloud Computing", "Cybersecurity"],
            "riasec": _cs_ws(82, 72, 30, 44, 50, 90),
            "primary": "cloud_devops_engineer",
            "secondary": "cybersecurity_analyst",
        },
    ]


def run_experiment_a() -> Dict[str, Any]:
    roles = load_career_roles()
    profiles = _build_career_benchmark_profiles()

    # Build TF-IDF role vectorizer for Baseline B2 (Pure Lexical Cosine)
    role_docs = [
        " ".join(
            [
                r["title"],
                r["domain"],
                r["description"],
                " ".join(r.get("core_skills", [])),
                " ".join(r.get("secondary_skills", [])),
                " ".join(r.get("interest_tags", [])),
            ]
        )
        for r in roles
    ]
    vec = TfidfVectorizer(stop_words="english")
    role_mat = vec.fit_transform(role_docs)

    rankings: Dict[str, List[List[str]]] = {
        "B1_WorkStyle_Interest_Only": [],
        "B2_Lexical_TFIDF_Only": [],
        "B3_Flat_Skill_Overlap": [],
        "B4_CV_ClaimedOnly_NoWorkStyle": [],
        "B5_CV_Claimed_With_WorkStyle": [],
        "CV_Full_EvidenceAware_WorkStyle": [],
    }

    verified_scores: List[float] = []
    claimed_ws_scores: List[float] = []
    unverified_scores: List[float] = []

    for p in profiles:
        skills_norm = set(normalize_skill_list(p["skills"]))
        interests_lower = {i.lower() for i in p["interests"]}

        # B1: Static Work-Style + Interest Only (cf. trait-only recommendation baselines)
        b1_scored = []
        for r in roles:
            r_tags = {t.lower() for t in r.get("interest_tags", [])}
            int_pct = (len(interests_lower & r_tags) / len(r_tags) * 100.0) if r_tags else 0.0
            ws_pct = compute_riasec_alignment(p["riasec"], r["id"])
            b1_scored.append((0.5 * ws_pct + 0.5 * int_pct, r["id"]))
        b1_scored.sort(reverse=True)
        rankings["B1_WorkStyle_Interest_Only"].append([rid for _, rid in b1_scored])

        # B2: Pure TF-IDF Lexical Cosine
        q_text = " ".join(p["skills"] + p["interests"])
        q_vec = vec.transform([q_text])
        sims = cosine_similarity(q_vec, role_mat).flatten()
        b2_scored = sorted([(float(sims[i]), roles[i]["id"]) for i in range(len(roles))], reverse=True)
        rankings["B2_Lexical_TFIDF_Only"].append([rid for _, rid in b2_scored])

        # B3: Unweighted Flat Skill Overlap (Jaccard)
        b3_scored = []
        for r in roles:
            req = set(r.get("core_skills", [])) | set(r.get("secondary_skills", []))
            jacc = (len(skills_norm & req) / len(skills_norm | req)) if (skills_norm or req) else 0.0
            b3_scored.append((jacc, r["id"]))
        b3_scored.sort(reverse=True)
        rankings["B3_Flat_Skill_Overlap"].append([rid for _, rid in b3_scored])

        # B4: CareerVision Ablated (Claimed-only, no evidence, no work-style)
        b4_recs = recommend_careers_explainable(
            student_skills=p["skills"],
            demonstrated_skills=[],
            student_interests=p["interests"],
            riasec_scores=None,
            top_n=len(roles),
        )
        rankings["B4_CV_ClaimedOnly_NoWorkStyle"].append([rec["id"] for rec in b4_recs])

        # B5: CareerVision Ablated (Claimed-only + CS Work-Style, no evidence)
        b5_recs = recommend_careers_explainable(
            student_skills=p["skills"],
            demonstrated_skills=[],
            student_interests=p["interests"],
            riasec_scores=p["riasec"],
            top_n=len(roles),
        )
        rankings["B5_CV_Claimed_With_WorkStyle"].append([rec["id"] for rec in b5_recs])

        # CV-Full: CareerVision Evidence-Aware + CS Work-Style
        cv_recs = recommend_careers_explainable(
            student_skills=p["skills"],
            demonstrated_skills=p["demonstrated"],
            student_interests=p["interests"],
            riasec_scores=p["riasec"],
            top_n=len(roles),
        )
        rankings["CV_Full_EvidenceAware_WorkStyle"].append([rec["id"] for rec in cv_recs])

        # Score separation check on candidates who actually have demonstrated skills
        if p["demonstrated"]:
            target_b4 = next(x["match_score"] for x in b4_recs if x["id"] == p["primary"])
            target_b5 = next(x["match_score"] for x in b5_recs if x["id"] == p["primary"])
            target_cv = next(x["match_score"] for x in cv_recs if x["id"] == p["primary"])
            unverified_scores.append(target_b4)
            claimed_ws_scores.append(target_b5)
            verified_scores.append(target_cv)

    overall_table = {}
    cold_start_indices = [i for i, p in enumerate(profiles) if p["cohort"] == "Cold-Start"]
    disambig_indices = [i for i, p in enumerate(profiles) if p["cohort"] == "Evidence-Disambig"]

    for model_name, ranked_all in rankings.items():
        overall = _compute_ranking_metrics(ranked_all, profiles)
        cold = _compute_ranking_metrics(
            [ranked_all[i] for i in cold_start_indices],
            [profiles[i] for i in cold_start_indices],
        )
        disambig = _compute_ranking_metrics(
            [ranked_all[i] for i in disambig_indices],
            [profiles[i] for i in disambig_indices],
        )
        overall_table[model_name] = {
            "all_24_profiles": overall,
            "cold_start_6_profiles": cold,
            "evidence_disambig_4_profiles": disambig,
        }

    return {
        "n_profiles": len(profiles),
        "n_roles": len(roles),
        "models": overall_table,
        "verification_score_sensitivity": {
            "n_verified_profiles": len(verified_scores),
            "mean_score_claimed_no_workstyle": round(statistics.mean(unverified_scores), 2),
            "mean_score_claimed_with_workstyle": round(statistics.mean(claimed_ws_scores), 2),
            "mean_score_full_evidence_workstyle": round(statistics.mean(verified_scores), 2),
            "mean_delta_workstyle_points": round(
                statistics.mean(claimed_ws_scores) - statistics.mean(unverified_scores), 2
            ),
            "mean_delta_evidence_points": round(
                statistics.mean(verified_scores) - statistics.mean(claimed_ws_scores), 2
            ),
            "mean_delta_points": round(
                statistics.mean(verified_scores) - statistics.mean(unverified_scores), 2
            ),
        },
    }


# ---------------------------------------------------------------------------
# Experiment B: Interview Answer Evaluation Calibration (18 Multi-Role Q&As)
# ---------------------------------------------------------------------------
def _build_interview_benchmark() -> List[Dict[str, Any]]:
    """
    18 rubric-annotated responses (Weak, Moderate, Strong) across 6 CS roles.
    Reference target scores follow transparent 0-100 rubric criteria:
      - Weak (18-30): Vague, misses key mechanism/concepts, no structured example.
      - Moderate (56-68): Partially accurate, hits ~half the concepts, lacks depth or trade-off.
      - Strong (86-94): Clear, technically accurate, covers core mechanisms + concrete trade-off/example.
    """
    cases = [
        # 1. Machine Learning Engineer
        {
            "role": "Machine Learning Engineer",
            "question": {
                "question": "When your Random Forest model gets 99% accuracy on training data but 68% on validation data, what is happening and how would you fix it?",
                "expected_concepts": ["overfitting", "variance", "max_depth", "cross-validation", "regularization", "pruning", "more data"],
            },
            "tier": "Weak",
            "human_target": 20.0,
            "answer": "Maybe the dataset is broken so I would run it again with more epochs or try another library.",
        },
        {
            "role": "Machine Learning Engineer",
            "question": {
                "question": "When your Random Forest model gets 99% accuracy on training data but 68% on validation data, what is happening and how would you fix it?",
                "expected_concepts": ["overfitting", "variance", "max_depth", "cross-validation", "regularization", "pruning", "more data"],
            },
            "tier": "Moderate",
            "human_target": 62.0,
            "answer": "This is overfitting because the trees memorized the training set. To fix it, I would limit max_depth and use cross-validation to check validation accuracy.",
        },
        {
            "role": "Machine Learning Engineer",
            "question": {
                "question": "When your Random Forest model gets 99% accuracy on training data but 68% on validation data, what is happening and how would you fix it?",
                "expected_concepts": ["overfitting", "variance", "max_depth", "cross-validation", "regularization", "pruning", "more data"],
            },
            "tier": "Strong",
            "human_target": 92.0,
            "answer": "First, the 99% vs 68% gap shows severe overfitting and high variance. For example, deep unpruned trees memorize noise in the training split. I would apply regularization constraints like reducing max_depth, increasing min_samples_leaf, and pruning tree complexity, while evaluating hyperparameters using stratified k-fold cross-validation and adding more data or feature selection to improve generalization.",
        },
        # 2. Data Scientist
        {
            "role": "Data Scientist",
            "question": {
                "question": "Why is accuracy misleading for a dataset where 98% of transactions are legitimate and only 2% are fraud, and which metrics should you track instead?",
                "expected_concepts": ["imbalanced", "precision", "recall", "f1", "roc-auc", "pr-auc", "false negative"],
            },
            "tier": "Weak",
            "human_target": 22.0,
            "answer": "Accuracy is fine most of the time because 98% is very high, you just need a good model.",
        },
        {
            "role": "Data Scientist",
            "question": {
                "question": "Why is accuracy misleading for a dataset where 98% of transactions are legitimate and only 2% are fraud, and which metrics should you track instead?",
                "expected_concepts": ["imbalanced", "precision", "recall", "f1", "roc-auc", "pr-auc", "false negative"],
            },
            "tier": "Moderate",
            "human_target": 60.0,
            "answer": "In an imbalanced dataset, predicting everything legitimate gets 98% accuracy while missing all fraud. Instead we should track precision, recall, and F1 score.",
        },
        {
            "role": "Data Scientist",
            "question": {
                "question": "Why is accuracy misleading for a dataset where 98% of transactions are legitimate and only 2% are fraud, and which metrics should you track instead?",
                "expected_concepts": ["imbalanced", "precision", "recall", "f1", "roc-auc", "pr-auc", "false negative"],
            },
            "tier": "Strong",
            "human_target": 91.0,
            "answer": "Because the classes are severely imbalanced, a trivial classifier predicting every case as legitimate achieves 98% accuracy yet misses every false negative fraud loss. Therefore, I prioritize recall to catch fraud, balance false alarms using precision and F1 score, and tune thresholds with PR-AUC rather than relying only on ROC-AUC.",
        },
        # 3. Backend Software Engineer
        {
            "role": "Backend Software Engineer",
            "question": {
                "question": "When a client sends an HTTP POST request to create a payment, what happens on the server, and how do you stop duplicate charges if Submit is clicked twice?",
                "expected_concepts": ["http", "status code", "authentication", "validation", "idempotency", "database"],
            },
            "tier": "Weak",
            "human_target": 24.0,
            "answer": "The server gets the request and saves it, and on the frontend we can disable the button quickly.",
        },
        {
            "role": "Backend Software Engineer",
            "question": {
                "question": "When a client sends an HTTP POST request to create a payment, what happens on the server, and how do you stop duplicate charges if Submit is clicked twice?",
                "expected_concepts": ["http", "status code", "authentication", "validation", "idempotency", "database"],
            },
            "tier": "Moderate",
            "human_target": 64.0,
            "answer": "First the server checks authentication and runs input validation before writing to the database. To prevent duplicate charges on double submit, we use an idempotency key and return the right HTTP status code.",
        },
        {
            "role": "Backend Software Engineer",
            "question": {
                "question": "When a client sends an HTTP POST request to create a payment, what happens on the server, and how do you stop duplicate charges if Submit is clicked twice?",
                "expected_concepts": ["http", "status code", "authentication", "validation", "idempotency", "database"],
            },
            "tier": "Strong",
            "human_target": 90.0,
            "answer": "When the HTTP POST arrives, the server verifies authentication tokens, performs strict payload validation, and wraps the payment write in a database transaction. Crucially, to guarantee safe retries if a user clicks Submit twice or a network retry occurs, the client sends a unique idempotency key stored with a unique constraint in the database so duplicate requests return the cached response and 201 or 200 status code rather than charging twice.",
        },
        # 4. Full Stack Developer
        {
            "role": "Full Stack Developer",
            "question": {
                "question": "In a React app talking to a separate backend API, how do JWT tokens keep users logged in, and why do browsers sometimes trigger a CORS error?",
                "expected_concepts": ["cors", "origin", "jwt", "token", "headers", "session"],
            },
            "tier": "Weak",
            "human_target": 21.0,
            "answer": "CORS is a bug in Chrome when APIs are slow, and JWT encrypts the database password.",
        },
        {
            "role": "Full Stack Developer",
            "question": {
                "question": "In a React app talking to a separate backend API, how do JWT tokens keep users logged in, and why do browsers sometimes trigger a CORS error?",
                "expected_concepts": ["cors", "origin", "jwt", "token", "headers", "session"],
            },
            "tier": "Moderate",
            "human_target": 61.0,
            "answer": "A JWT token stores signed user identity so each API request includes it in the Authorization header instead of keeping server session state. A CORS error happens when the frontend origin differs from the backend origin.",
        },
        {
            "role": "Full Stack Developer",
            "question": {
                "question": "In a React app talking to a separate backend API, how do JWT tokens keep users logged in, and why do browsers sometimes trigger a CORS error?",
                "expected_concepts": ["cors", "origin", "jwt", "token", "headers", "session"],
            },
            "tier": "Strong",
            "human_target": 89.0,
            "answer": "After login, the backend issues a signed JWT token or HttpOnly session cookie containing claims and expiry, which React sends in request headers to authenticate stateless endpoints. Browsers enforce Same-Origin security, so when the React origin (protocol, host, port) differs from the backend, the browser triggers a CORS error unless the backend explicitly returns Access-Control-Allow-Origin and allowed method headers.",
        },
        # 5. AI / NLP Engineer
        {
            "role": "AI / NLP Engineer",
            "question": {
                "question": "How does Retrieval-Augmented Generation (RAG) reduce LLM hallucinations, and how do you measure if retrieval is finding the right chunks?",
                "expected_concepts": ["chunking", "embedding", "retrieval", "context", "precision", "recall", "grounding", "hallucination"],
            },
            "tier": "Weak",
            "human_target": 23.0,
            "answer": "RAG makes ChatGPT smarter because it adds a bigger prompt and trains the weights every day.",
        },
        {
            "role": "AI / NLP Engineer",
            "question": {
                "question": "How does Retrieval-Augmented Generation (RAG) reduce LLM hallucinations, and how do you measure if retrieval is finding the right chunks?",
                "expected_concepts": ["chunking", "embedding", "retrieval", "context", "precision", "recall", "grounding", "hallucination"],
            },
            "tier": "Moderate",
            "human_target": 63.0,
            "answer": "RAG reduces hallucination by using embedding search to fetch relevant document context into the prompt before answering. We can tune chunking size and check retrieval recall on test questions.",
        },
        {
            "role": "AI / NLP Engineer",
            "question": {
                "question": "How does Retrieval-Augmented Generation (RAG) reduce LLM hallucinations, and how do you measure if retrieval is finding the right chunks?",
                "expected_concepts": ["chunking", "embedding", "retrieval", "context", "precision", "recall", "grounding", "hallucination"],
            },
            "tier": "Strong",
            "human_target": 92.0,
            "answer": "RAG reduces hallucination through context grounding: instead of relying purely on parametric memory, the pipeline splits documents via semantic chunking, encodes them with an embedding model, and performs top-k retrieval so the LLM answers strictly from cited context. For evaluation, I separate retriever quality—measured by recall@k and context precision on annotated queries—from generator faithfulness checks verifying that claims trace back to retrieved passages.",
        },
        # 6. Cybersecurity Analyst
        {
            "role": "Cybersecurity Analyst",
            "question": {
                "question": "How does SQL Injection differ from Cross-Site Scripting (XSS), and what specific coding fix prevents each attack?",
                "expected_concepts": ["parameterized query", "prepared statement", "sanitization", "encoding", "csp", "input validation"],
            },
            "tier": "Weak",
            "human_target": 19.0,
            "answer": "Both are virus attacks on the browser so installing HTTPS firewall fixes both completely.",
        },
        {
            "role": "Cybersecurity Analyst",
            "question": {
                "question": "How does SQL Injection differ from Cross-Site Scripting (XSS), and what specific coding fix prevents each attack?",
                "expected_concepts": ["parameterized query", "prepared statement", "sanitization", "encoding", "csp", "input validation"],
            },
            "tier": "Moderate",
            "human_target": 60.0,
            "answer": "SQL injection attacks the backend database through unescaped queries, whereas XSS injects malicious JavaScript into the user's browser. Parameterized queries prevent SQLi and sanitization helps block XSS.",
        },
        {
            "role": "Cybersecurity Analyst",
            "question": {
                "question": "How does SQL Injection differ from Cross-Site Scripting (XSS), and what specific coding fix prevents each attack?",
                "expected_concepts": ["parameterized query", "prepared statement", "sanitization", "encoding", "csp", "input validation"],
            },
            "tier": "Strong",
            "human_target": 91.0,
            "answer": "SQL Injection exploits server-side query concatenation to alter database commands, whereas XSS executes untrusted scripts inside the victim's browser. To prevent SQL Injection, always use a parameterized query or prepared statement alongside strict input validation so user input is never parsed as SQL syntax. To prevent XSS, apply context-aware output encoding, HTML sanitization for rich text, and a restrictive Content Security Policy (CSP) header.",
        },
        # 7. Data Analyst
        {
            "role": "Data Analyst",
            "question": {
                "question": "A SQL query joining two large tables takes 20 seconds to run. How would you diagnose the bottleneck and speed it up without indexing every column?",
                "expected_concepts": ["explain", "index", "join", "filter", "scan", "write overhead"],
            },
            "tier": "Weak",
            "human_target": 20.0,
            "answer": "I would add indexes to all columns in the database so every query becomes fast.",
        },
        {
            "role": "Data Analyst",
            "question": {
                "question": "A SQL query joining two large tables takes 20 seconds to run. How would you diagnose the bottleneck and speed it up without indexing every column?",
                "expected_concepts": ["explain", "index", "join", "filter", "scan", "write overhead"],
            },
            "tier": "Moderate",
            "human_target": 61.0,
            "answer": "I would run EXPLAIN to find slow full table scans and add an index on the join and filter columns. Indexing every column slows down writes.",
        },
        {
            "role": "Data Analyst",
            "question": {
                "question": "A SQL query joining two large tables takes 20 seconds to run. How would you diagnose the bottleneck and speed it up without indexing every column?",
                "expected_concepts": ["explain", "index", "join", "filter", "scan", "write overhead"],
            },
            "tier": "Strong",
            "human_target": 91.0,
            "answer": "First, I inspect the query plan using EXPLAIN ANALYZE to see where sequential table scan operations occur. Then I create selective B-tree indexes on the join keys and WHERE filter predicates, push filters earlier to shrink intermediate rows, and avoid indexing every column because extra indexes increase storage and write overhead during inserts and updates.",
        },
        # 8. Cloud & DevOps Engineer
        {
            "role": "Cloud & DevOps Engineer",
            "question": {
                "question": "How does a multi-stage Dockerfile reduce final container image size, and why does instruction order affect build caching?",
                "expected_concepts": ["layers", "cache", "multi-stage", "image size", "requirements", "runtime"],
            },
            "tier": "Weak",
            "human_target": 21.0,
            "answer": "Docker runs faster if you delete comments from the Dockerfile and restart the server.",
        },
        {
            "role": "Cloud & DevOps Engineer",
            "question": {
                "question": "How does a multi-stage Dockerfile reduce final container image size, and why does instruction order affect build caching?",
                "expected_concepts": ["layers", "cache", "multi-stage", "image size", "requirements", "runtime"],
            },
            "tier": "Moderate",
            "human_target": 62.0,
            "answer": "Docker caches layers by line order, so copying requirements before source code avoids reinstalling dependencies on every edit. A multi-stage build copies only compiled outputs into a smaller runtime image.",
        },
        {
            "role": "Cloud & DevOps Engineer",
            "question": {
                "question": "How does a multi-stage Dockerfile reduce final container image size, and why does instruction order affect build caching?",
                "expected_concepts": ["layers", "cache", "multi-stage", "image size", "requirements", "runtime"],
            },
            "tier": "Strong",
            "human_target": 90.0,
            "answer": "Each Dockerfile instruction creates a cached layer; if an early layer changes, all subsequent layers invalidate cache. Therefore, copying requirements first and source code later preserves dependency cache during rapid edits. In a multi-stage build, build compilers stay in a heavy builder stage while only artifacts and minimal runtime dependencies are copied into a slim final image, sharply reducing image size and attack surface.",
        },
        # 9. Data Engineer
        {
            "role": "Data Engineer",
            "question": {
                "question": "In an ETL pipeline, what does idempotency mean, and how do you prevent duplicate records when a failed batch job is retried?",
                "expected_concepts": ["idempotent", "duplicate", "upsert", "partition", "retry", "transaction"],
            },
            "tier": "Weak",
            "human_target": 22.0,
            "answer": "If a pipeline fails, I delete the entire database manually and run the Python script again.",
        },
        {
            "role": "Data Engineer",
            "question": {
                "question": "In an ETL pipeline, what does idempotency mean, and how do you prevent duplicate records when a failed batch job is retried?",
                "expected_concepts": ["idempotent", "duplicate", "upsert", "partition", "retry", "transaction"],
            },
            "tier": "Moderate",
            "human_target": 62.0,
            "answer": "An idempotent pipeline produces the same result even if retried. We can use upsert or overwrite a date partition inside a transaction so duplicate rows are not inserted.",
        },
        {
            "role": "Data Engineer",
            "question": {
                "question": "In an ETL pipeline, what does idempotency mean, and how do you prevent duplicate records when a failed batch job is retried?",
                "expected_concepts": ["idempotent", "duplicate", "upsert", "partition", "retry", "transaction"],
            },
            "tier": "Strong",
            "human_target": 91.0,
            "answer": "Idempotency ensures that executing the same batch retry multiple times yields identical target state without duplicate records. In practice, I design atomic partition overwrites by execution date or MERGE/upsert operations keyed on deterministic primary keys wrapped in a database transaction, so partial failures roll back cleanly and retries never corrupt downstream tables.",
        },
        # 10. Frontend Developer
        {
            "role": "Frontend Developer",
            "question": {
                "question": "When a React list dashboard lags on every keystroke, how do you diagnose and prevent unnecessary component re-renders?",
                "expected_concepts": ["state", "memo", "key", "re-render", "debounce", "profiler"],
            },
            "tier": "Weak",
            "human_target": 20.0,
            "answer": "React is slow because JavaScript runs in the browser, so I would switch to plain HTML.",
        },
        {
            "role": "Frontend Developer",
            "question": {
                "question": "When a React list dashboard lags on every keystroke, how do you diagnose and prevent unnecessary component re-renders?",
                "expected_concepts": ["state", "memo", "key", "re-render", "debounce", "profiler"],
            },
            "tier": "Moderate",
            "human_target": 61.0,
            "answer": "I would use React Profiler to see which components re-render, keep input state local, use stable key props, and apply React.memo or debounce the search filter.",
        },
        {
            "role": "Frontend Developer",
            "question": {
                "question": "When a React list dashboard lags on every keystroke, how do you diagnose and prevent unnecessary component re-renders?",
                "expected_concepts": ["state", "memo", "key", "re-render", "debounce", "profiler"],
            },
            "tier": "Strong",
            "human_target": 90.0,
            "answer": "First, I record a trace with React DevTools Profiler to identify which child rows re-render on input state updates. Then I colocate input state closer to the search box, wrap expensive row components with React.memo and useMemo, ensure stable unique key attributes rather than array indexes, and debounce filtering or API calls so typing remains responsive.",
        },
        # 11. Machine Learning Engineer (Q2: Data Leakage & Pipelines)
        {
            "role": "Machine Learning Engineer",
            "question": {
                "question": "Why does fitting StandardScaler on the full dataset before train-test splitting cause data leakage, and how does a Scikit-learn Pipeline prevent it?",
                "expected_concepts": ["leakage", "fit", "transform", "train", "test", "pipeline", "cross-validation"],
            },
            "tier": "Weak",
            "human_target": 21.0,
            "answer": "Scaling before splitting is actually better because the scaler sees more numbers and becomes more accurate.",
        },
        {
            "role": "Machine Learning Engineer",
            "question": {
                "question": "Why does fitting StandardScaler on the full dataset before train-test splitting cause data leakage, and how does a Scikit-learn Pipeline prevent it?",
                "expected_concepts": ["leakage", "fit", "transform", "train", "test", "pipeline", "cross-validation"],
            },
            "tier": "Moderate",
            "human_target": 62.0,
            "answer": "Fitting on the full dataset causes data leakage because test mean and variance leak into training. A Scikit-learn Pipeline fits the scaler only on the train fold and transforms test separately.",
        },
        {
            "role": "Machine Learning Engineer",
            "question": {
                "question": "Why does fitting StandardScaler on the full dataset before train-test splitting cause data leakage, and how does a Scikit-learn Pipeline prevent it?",
                "expected_concepts": ["leakage", "fit", "transform", "train", "test", "pipeline", "cross-validation"],
            },
            "tier": "Strong",
            "human_target": 91.0,
            "answer": "Computing fit_transform before splitting leaks the test distribution's mean and standard deviation into training, producing overly optimistic validation scores. Wrapping StandardScaler inside a Scikit-learn Pipeline ensures fit runs strictly on each training split during train-test evaluation and k-fold cross-validation, while transform applies those frozen training statistics to unseen test folds.",
        },
        # 12. Backend Software Engineer (Q2: Async Event Loop & Background Jobs)
        {
            "role": "Backend Software Engineer",
            "question": {
                "question": "In FastAPI, why can a slow blocking call inside an async def route stall other requests, and how should you handle a 15-second task?",
                "expected_concepts": ["event loop", "blocking", "async", "background", "queue", "timeout", "worker"],
            },
            "tier": "Weak",
            "human_target": 22.0,
            "answer": "Adding async def automatically makes all Python code multi-threaded so nothing can ever block.",
        },
        {
            "role": "Backend Software Engineer",
            "question": {
                "question": "In FastAPI, why can a slow blocking call inside an async def route stall other requests, and how should you handle a 15-second task?",
                "expected_concepts": ["event loop", "blocking", "async", "background", "queue", "timeout", "worker"],
            },
            "tier": "Moderate",
            "human_target": 61.0,
            "answer": "A blocking call freezes the single-threaded async event loop for other users. For a 15-second job, we should offload it to a background worker queue and avoid HTTP timeout.",
        },
        {
            "role": "Backend Software Engineer",
            "question": {
                "question": "In FastAPI, why can a slow blocking call inside an async def route stall other requests, and how should you handle a 15-second task?",
                "expected_concepts": ["event loop", "blocking", "async", "background", "queue", "timeout", "worker"],
            },
            "tier": "Strong",
            "human_target": 90.0,
            "answer": "FastAPI runs async def routes on a single-threaded asyncio event loop, so synchronous blocking I/O or CPU work prevents the loop from switching to concurrent requests. For a 15-second task, I return an immediate 202 Accepted job ID, dispatch execution to a background worker queue (or threadpool for short sync calls), enforce request timeout limits, and expose a status polling endpoint.",
        },
    ]
    return cases


def _score_tier(score: float) -> str:
    if score >= 75.0:
        return "Strong"
    if score >= 45.0:
        return "Moderate"
    return "Weak"


def _eval_metrics(preds: List[float], targets: List[float], tiers: List[str], latencies_ms: List[float]) -> Dict[str, Any]:
    p_arr = np.array(preds, dtype=float)
    t_arr = np.array(targets, dtype=float)
    mae = float(np.mean(np.abs(p_arr - t_arr)))
    rmse = float(np.sqrt(np.mean((p_arr - t_arr) ** 2)))
    pr, _ = pearsonr(p_arr, t_arr)
    sr, _ = spearmanr(p_arr, t_arr)
    tier_acc = sum(_score_tier(p) == t for p, t in zip(preds, tiers)) / len(tiers) * 100.0
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "pearson_r": round(float(pr), 4),
        "spearman_rho": round(float(sr), 4),
        "tier_accuracy_pct": round(tier_acc, 1),
        "mean_latency_ms": round(statistics.mean(latencies_ms), 2),
    }


def run_experiment_b(run_live_llm: bool = True) -> Dict[str, Any]:
    cases = _build_interview_benchmark()
    targets = [c["human_target"] for c in cases]
    tiers = [c["tier"] for c in cases]

    tfidf_preds, tfidf_lat = [], []
    kw_preds, kw_lat = [], []
    offline_preds, offline_lat = [], []
    llm_preds, llm_lat = [], []
    llm_providers: List[str] = []

    for c in cases:
        q = c["question"]
        ans = c["answer"]
        expected = q["expected_concepts"]
        ref_doc = q["question"] + " " + " ".join(expected)

        # 1. Pure TF-IDF Cosine Baseline
        t0 = time.perf_counter()
        v = TfidfVectorizer(stop_words="english")
        mat = v.fit_transform([ref_doc, ans])
        sim = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
        tfidf_preds.append(round(min(100.0, sim * 165.0), 1))
        tfidf_lat.append((time.perf_counter() - t0) * 1000.0)

        # 2. Pure Concept Keyword Match
        t0 = time.perf_counter()
        ans_low = ans.lower()
        hits = sum(1 for kw in expected if kw.lower() in ans_low)
        kw_preds.append(round((hits / max(len(expected), 1)) * 100.0, 1))
        kw_lat.append((time.perf_counter() - t0) * 1000.0)

        # 3. CareerVision Offline Hybrid Rubric
        t0 = time.perf_counter()
        res_off = evaluate_interview_answer(q, ans, c["role"], use_llm_if_available=False)
        offline_preds.append(float(res_off["overall_score"]))
        offline_lat.append((time.perf_counter() - t0) * 1000.0)

        # 4. CareerVision Live LLM Evaluator (Groq) if configured
        if run_live_llm and has_configured_llm():
            t0 = time.perf_counter()
            res_llm = evaluate_interview_answer(q, ans, c["role"], use_llm_if_available=True)
            llm_preds.append(float(res_llm["overall_score"]))
            llm_lat.append((time.perf_counter() - t0) * 1000.0)
            llm_providers.append(str(res_llm.get("mode", "")))
            time.sleep(0.25)

    evaluators: Dict[str, Any] = {
        "B1_Pure_TFIDF_Cosine": _eval_metrics(tfidf_preds, targets, tiers, tfidf_lat),
        "B2_Concept_Keyword_Hit": _eval_metrics(kw_preds, targets, tiers, kw_lat),
        "CV_Offline_Hybrid_Rubric": _eval_metrics(offline_preds, targets, tiers, offline_lat),
    }

    if llm_preds:
        fallback_count = sum(1 for m in llm_providers if "Offline" in m)
        evaluators["CV_Live_Groq_LLM"] = {
            **_eval_metrics(llm_preds, targets, tiers, llm_lat),
            "provider_sample": llm_providers[0] if llm_providers else "",
            "fallback_count": fallback_count,
        }

    # Tier breakdown for Offline Hybrid vs Live LLM
    tier_means: Dict[str, Dict[str, float]] = {}
    for tier_name in ("Weak", "Moderate", "Strong"):
        idxs = [i for i, t in enumerate(tiers) if t == tier_name]
        tier_means[tier_name] = {
            "human_target": round(statistics.mean([targets[i] for i in idxs]), 1),
            "tfidf_baseline": round(statistics.mean([tfidf_preds[i] for i in idxs]), 1),
            "keyword_baseline": round(statistics.mean([kw_preds[i] for i in idxs]), 1),
            "cv_offline_hybrid": round(statistics.mean([offline_preds[i] for i in idxs]), 1),
        }
        if llm_preds:
            tier_means[tier_name]["cv_live_llm"] = round(statistics.mean([llm_preds[i] for i in idxs]), 1)

    return {
        "n_responses": len(cases),
        "evaluators": evaluators,
        "tier_means": tier_means,
    }


# ---------------------------------------------------------------------------
# Experiment C: Counterfactual Uplift & BKT Skill Verification Progression
# ---------------------------------------------------------------------------
def run_experiment_c() -> Dict[str, Any]:
    roles = load_career_roles()
    role_rows = []
    plus_1_gains, plus_2_gains, plus_3_gains = [], [], []

    for r in roles:
        starter = r["core_skills"][:2] + r.get("secondary_skills", [])[:1]
        cf = compute_counterfactuals(
            student_skills=starter,
            demonstrated_skills=starter[:1],
            student_interests=r.get("interest_tags", [])[:2],
            role_id=r["id"],
            riasec_scores=ROLE_RIASEC_PROFILE.get(r["id"]),
        )
        base = cf["current_score"]
        scenarios = cf.get("scenarios", [])
        s1 = scenarios[0]["after_score"] if len(scenarios) >= 1 else base
        s2 = scenarios[1]["after_score"] if len(scenarios) >= 2 else s1
        s3 = scenarios[2]["after_score"] if len(scenarios) >= 3 else s2
        g1 = round(s1 - base, 1)
        g2 = round(s2 - base, 1)
        g3 = round(s3 - base, 1)
        plus_1_gains.append(g1)
        plus_2_gains.append(g2)
        plus_3_gains.append(g3)
        role_rows.append(
            {
                "role_id": r["id"],
                "role_title": r["title"],
                "baseline_score": base,
                "score_plus_1": s1,
                "score_plus_2": s2,
                "score_plus_3": s3,
                "gain_1": g1,
                "gain_2": g2,
                "gain_3": g3,
            }
        )

    # Verify skill quiz confidence transitions across real quizzes in skill_quizzes.json
    quizzes = load_skill_quizzes()
    tested_skills = list(quizzes.keys())[:5]
    quiz_transitions = []
    for sk in tested_skills:
        qs = quizzes[sk]
        n_q = len(qs)
        # Simulate failing attempt (all wrong) vs intermediate pass (>=65%) vs mastery (100%)
        fail_ans = [(q["answer_index"] + 1) % len(q["options"]) for q in qs]
        k_inter = math.ceil(0.65 * n_q)
        inter_ans = [
            q["answer_index"] if idx < k_inter else (q["answer_index"] + 1) % len(q["options"])
            for idx, q in enumerate(qs)
        ]
        pass_ans = [q["answer_index"] for q in qs]

        r_fail = grade_skill_quiz(sk, fail_ans)
        r_inter = grade_skill_quiz(sk, inter_ans)
        r_pass = grade_skill_quiz(sk, pass_ans)
        quiz_transitions.append(
            {
                "skill": sk,
                "n_questions": n_q,
                "low_attempt": {"score_pct": r_fail["score_pct"], "status": r_fail["status"], "conf": r_fail["confidence"]},
                "intermediate_attempt": {"score_pct": r_inter["score_pct"], "status": r_inter["status"], "conf": r_inter["confidence"]},
                "mastery_attempt": {"score_pct": r_pass["score_pct"], "status": r_pass["status"], "conf": r_pass["confidence"]},
            }
        )

    return {
        "n_roles_evaluated": len(role_rows),
        "mean_baseline_score": round(statistics.mean(r["baseline_score"] for r in role_rows), 1),
        "mean_gain_plus_1_skill": round(statistics.mean(plus_1_gains), 1),
        "mean_gain_plus_2_skills": round(statistics.mean(plus_2_gains), 1),
        "mean_gain_plus_3_skills": round(statistics.mean(plus_3_gains), 1),
        "role_uplifts": role_rows,
        "skill_verification_lifecycle": quiz_transitions,
    }


# ---------------------------------------------------------------------------
# Experiment D: Coding Sandbox Security Audit & Concurrent API Load Benchmark
# ---------------------------------------------------------------------------
def _percentile(sorted_vals: List[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * (pct / 100.0)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] * (hi - idx) + sorted_vals[hi] * (idx - lo)


def _probe_http(url: str) -> Tuple[int, float]:
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=8) as resp:
            _ = resp.read()
            return resp.status, (time.perf_counter() - t0) * 1000.0
    except Exception:
        return 0, (time.perf_counter() - t0) * 1000.0


def run_experiment_d() -> Dict[str, Any]:
    sandbox = get_sandbox_info()

    # 1. Adversarial unsafe payloads
    adversarial_cases = [
        ("two_sum", "python", "import os\ndef two_sum(n, t): return os.listdir('.')"),
        ("two_sum", "python", "import subprocess\ndef two_sum(n, t): return []"),
        ("two_sum", "python", "def two_sum(n, t): return eval('t')"),
        ("two_sum", "python", "def two_sum(n, t): return open('/etc/passwd').read()"),
        (
            "two_sum",
            "java",
            "public class Solution { public static int[] twoSum(int[] a, int t){ try{ Runtime.getRuntime().exec(\"ls\"); }catch(Exception e){} return new int[]{0,1}; } }",
        ),
    ]
    blocked = 0
    block_details = []
    for pid, lang, code in adversarial_cases:
        res = execute_dsa_code(pid, lang, code, mode="submit")
        is_blocked = "Security Policy Violation" in (res.get("compile_error") or "")
        if is_blocked:
            blocked += 1
        block_details.append(
            {
                "lang": lang,
                "blocked": is_blocked,
                "message": (res.get("compile_error") or "")[:90],
            }
        )

    # 2. Valid DSA algorithmic solutions (public + hidden test cases via mode='submit')
    valid_solutions = [
        (
            "two_sum",
            "def two_sum(nums, target):\n    seen = {}\n    for i, x in enumerate(nums):\n        if target - x in seen:\n            return [seen[target - x], i]\n        seen[x] = i\n    return []\n",
        ),
        (
            "valid_parentheses",
            "def is_valid(s):\n    pairs = {')': '(', ']': '[', '}': '{'}\n    st = []\n    for ch in s:\n        if ch in pairs:\n            if not st or st.pop() != pairs[ch]:\n                return False\n        else:\n            st.append(ch)\n    return not st\n",
        ),
        (
            "binary_search",
            "def binary_search(nums, target):\n    lo, hi = 0, len(nums) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if nums[mid] == target:\n            return mid\n        if nums[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1\n",
        ),
    ]
    dsa_runs = []
    for pid, code in valid_solutions:
        res = execute_dsa_code(pid, "python", code, mode="submit")
        dsa_runs.append(
            {
                "problem_id": pid,
                "status": res["status"],
                "passed": res["passed_count"],
                "total": res["total_count"],
                "runtime_ms": res["runtime_ms"],
            }
        )

    # 3. Live Multi-User API Concurrency Load Check (against PostgreSQL 17 + FastAPI if running)
    concurrency_results = []
    health_code, _ = _probe_http("http://127.0.0.1:8000/api/health")
    live_server_active = health_code == 200
    if live_server_active:
        target_url = "http://127.0.0.1:8000/api/health"
        for workers, total_reqs in ((10, 60), (25, 100), (50, 150)):
            latencies: List[float] = []
            ok_count = 0
            t_batch_start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as ex:
                futs = [ex.submit(_probe_http, target_url) for _ in range(total_reqs)]
                for fut in as_completed(futs):
                    status, ms = fut.result()
                    if status == 200:
                        ok_count += 1
                    latencies.append(ms)
            wall_s = max(time.perf_counter() - t_batch_start, 1e-6)
            latencies.sort()
            concurrency_results.append(
                {
                    "concurrent_workers": workers,
                    "total_requests": total_reqs,
                    "success_rate_pct": round((ok_count / total_reqs) * 100.0, 1),
                    "throughput_rps": round(total_reqs / wall_s, 1),
                    "p50_ms": round(_percentile(latencies, 50), 2),
                    "p95_ms": round(_percentile(latencies, 95), 2),
                    "p99_ms": round(_percentile(latencies, 99), 2),
                }
            )

    return {
        "sandbox_mode": sandbox,
        "security_audit": {
            "total_adversarial_payloads": len(adversarial_cases),
            "blocked_count": blocked,
            "block_rate_pct": round((blocked / len(adversarial_cases)) * 100.0, 1),
            "details": block_details,
        },
        "dsa_submission_benchmarks": dsa_runs,
        "live_server_active": live_server_active,
        "concurrency_benchmark": concurrency_results,
    }


def main() -> None:
    print("Running CareerVision Reproducible IEEE Benchmark Suite...")
    t0 = time.perf_counter()

    exp_a = run_experiment_a()
    print("[A] Career Recommendation Baselines complete.")

    exp_b = run_experiment_b(run_live_llm=True)
    print("[B] Interview Answer Evaluation Calibration complete.")

    exp_c = run_experiment_c()
    print("[C] Counterfactual Remediation & Skill Lifecycle complete.")

    exp_d = run_experiment_d()
    print("[D] Sandbox Security & Multi-User Concurrency complete.")

    payload = {
        "metadata": {
            "generated_at_epoch": int(time.time()),
            "total_elapsed_s": round(time.perf_counter() - t0, 2),
            "llm_configured": has_configured_llm(),
            "groq_model": os.getenv("GROQ_MODEL", "") if has_configured_llm() else "",
            "sbert_installed": importlib.util.find_spec("sentence_transformers") is not None,
        },
        "experiment_a_career_recommendation": exp_a,
        "experiment_b_interview_calibration": exp_b,
        "experiment_c_remediation_uplift": exp_c,
        "experiment_d_sandbox_and_concurrency": exp_d,
    }

    out_path = ROOT / "docs" / "ieee_benchmark_results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved results to {out_path}")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
