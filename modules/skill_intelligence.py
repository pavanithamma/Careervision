"""
AI Skill Intelligence module:
- Distinguishes Claimed (resume) vs. In Progress vs. Demonstrated (quiz/DSA verified) skills
- Grades technical skill micro-assessments
- Builds a NetworkX Skill-Career Knowledge Graph for visualization
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

from modules.career_recommender import load_career_roles
from utils.llm_client import call_configured_llm_json, has_configured_llm
from utils.skill_extractor import get_skill_category_map, normalize_skill_list

QUIZ_DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "skill_quizzes.json"


def load_skill_quizzes(path: Path = QUIZ_DATA_PATH) -> Dict[str, List[Dict[str, Any]]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f).get("quizzes", {})


def get_available_quiz_topics(
    claimed_skills: List[str] | None = None,
    demonstrated_skills: List[str] | None = None,
    custom_quizzes: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> List[Dict[str, Any]]:
    """
    Return verification quizzes ordered adaptively:
    1. Claimed (unverified) resume skills first
    2. Remaining unverified skills
    3. Already-demonstrated skills (available for reassessment)
    """
    quizzes = load_skill_quizzes()
    if custom_quizzes:
        quizzes = {**quizzes, **custom_quizzes}
    claimed_set = set(claimed_skills or [])
    demo_set = set(demonstrated_skills or [])

    topics = []
    for skill, qs in quizzes.items():
        if skill in claimed_set and skill not in demo_set:
            priority = 0
            badge = "Verify Resume Claim"
        elif skill not in demo_set:
            priority = 1
            badge = "Recommended Check"
        else:
            priority = 2
            badge = "Verified (Retake)"

        topics.append(
            {
                "skill": skill,
                "priority": priority,
                "badge": badge,
                "question_count": len(qs),
                "questions": [
                    {"index": idx, "question": q["question"], "options": q["options"]}
                    for idx, q in enumerate(qs)
                ],
            }
        )

    topics.sort(key=lambda t: (t["priority"], t["skill"]))
    return topics


def generate_fresh_skill_quiz(skill: str, exclude_questions: List[str] | None = None) -> Tuple[List[Dict[str, Any]], str]:
    """
    Generate 4 fresh, understandable MCQ verification questions for `skill` using
    the configured internal LLM provider. Returns `(questions, provider_label)` or
    `([], "")` when offline/unavailable.
    """
    if not has_configured_llm():
        return [], ""
    avoid = [q.strip() for q in (exclude_questions or []) if q.strip()][:8]
    prompt = (
        f"Create 4 clear, practical multiple-choice technical verification questions for the skill '{skill}' "
        "aimed at a Computer Science undergraduate student.\n"
        "Questions must be unambiguous, practical, and solvable without trick wording.\n"
        + ("Do NOT repeat these prior questions:\n" + "\n".join(f"- {q}" for q in avoid) + "\n\n" if avoid else "")
        + 'Return strict JSON: {"questions": [{"question": "...", "options": ["A", "B", "C", "D"], "answer_index": 0}]}'
    )
    parsed, provider = call_configured_llm_json(prompt, timeout=14, temperature=0.65)
    items = (parsed or {}).get("questions") if isinstance(parsed, dict) else None
    if not isinstance(items, list):
        return [], ""

    clean: List[Dict[str, Any]] = []
    avoid_set = set(avoid)
    for item in items:
        if not isinstance(item, dict):
            continue
        q_txt = str(item.get("question", "")).strip()
        opts = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]
        ans_idx = item.get("answer_index", -1)
        if (
            len(q_txt) >= 12
            and q_txt not in avoid_set
            and len(opts) >= 3
            and isinstance(ans_idx, int)
            and 0 <= ans_idx < len(opts)
        ):
            clean.append({"question": q_txt, "options": opts[:4], "answer_index": ans_idx})
    return clean[:5], provider


def grade_skill_quiz(
    skill: str,
    selected_indices: List[int],
    custom_questions: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Evaluate a student's answers on a skill verification quiz and compute
    resulting proficiency level and confidence score.
    """
    if custom_questions:
        questions = custom_questions
    else:
        quizzes = load_skill_quizzes()
        questions = quizzes.get(skill, [])
    if not questions:
        raise ValueError(f"No verification quiz found for '{skill}'.")

    correct = 0
    review: List[Dict[str, Any]] = []
    for idx, q in enumerate(questions):
        chosen = selected_indices[idx] if idx < len(selected_indices) else -1
        is_right = chosen == q["answer_index"]
        if is_right:
            correct += 1
        review.append(
            {
                "question": q["question"],
                "chosen_index": chosen,
                "correct_index": q["answer_index"],
                "correct_option": q["options"][q["answer_index"]],
                "is_correct": is_right,
            }
        )

    total = len(questions)
    accuracy = correct / total if total else 0.0

    if accuracy >= 0.85:
        status = "Demonstrated"
        proficiency = "Advanced"
        confidence = 0.92
    elif accuracy >= 0.65:
        status = "Demonstrated"
        proficiency = "Intermediate"
        confidence = 0.78
    else:
        status = "In Progress"
        proficiency = "Beginner"
        confidence = 0.45

    return {
        "skill": skill,
        "correct": correct,
        "total": total,
        "score_pct": round(accuracy * 100.0, 1),
        "status": status,
        "proficiency": proficiency,
        "confidence": confidence,
        "review": review,
    }


def build_skill_ledger(
    resume_skills: List[str],
    evidence_rows: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Combine resume-extracted skills and stored verification evidence into one ledger.
    """
    category_map = get_skill_category_map()
    by_skill: Dict[str, Dict[str, Any]] = {}

    for row in evidence_rows:
        by_skill[row["skill_name"]] = {
            "skill": row["skill_name"],
            "category": category_map.get(row["skill_name"], "Other"),
            "status": row["status"],
            "proficiency": row["proficiency"],
            "confidence": row["confidence"],
            "sources": row["sources"],
        }

    for sk in normalize_skill_list(resume_skills):
        if sk not in by_skill:
            by_skill[sk] = {
                "skill": sk,
                "category": category_map.get(sk, "Other"),
                "status": "Claimed",
                "proficiency": "Beginner",
                "confidence": 45.0,
                "sources": ["Resume"],
            }

    order = {"Demonstrated": 0, "In Progress": 1, "Claimed": 2}
    return sorted(by_skill.values(), key=lambda x: (order.get(x["status"], 3), -x["confidence"], x["skill"]))


def build_knowledge_graph(
    student_name: str,
    skill_ledger: List[Dict[str, Any]],
    focus_role_ids: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Construct a NetworkX bipartite/tripartite Knowledge Graph linking:
    Student -> Skills (Claimed / Demonstrated) -> Target Career Roles (Core / Secondary)
    and return deterministic 2D layout coordinates for interactive SVG rendering.
    """
    G = nx.Graph()
    roles = load_career_roles()
    if focus_role_ids:
        roles = [r for r in roles if r["id"] in set(focus_role_ids)] or roles[:4]
    else:
        roles = roles[:5]

    student_node = "student_root"
    G.add_node(student_node, label=student_name or "Student", kind="student", status="Active")

    ledger_map = {item["skill"]: item for item in skill_ledger}

    # Prioritize student's own active skills + target role core skills, capped at 20 nodes for clean layout
    target_core = roles[0].get("core_skills", []) if roles else []
    prioritized_skills: List[str] = []
    seen_sk: set[str] = set()
    for sk in list(ledger_map.keys()) + list(target_core) + sorted(
        {c for role in roles for c in role.get("core_skills", [])}
    ):
        if sk not in seen_sk:
            seen_sk.add(sk)
            prioritized_skills.append(sk)

    skill_list = sorted(prioritized_skills[:20])
    skill_set = set(skill_list)

    for skill in skill_list:
        info = ledger_map.get(skill)
        status = info["status"] if info else "Missing"
        G.add_node(f"skill:{skill}", label=skill, kind="skill", status=status)
        if info:
            G.add_edge(
                student_node,
                f"skill:{skill}",
                relation=status.upper(),
                weight=2 if status == "Demonstrated" else 1,
            )

    for role in roles:
        rnode = f"role:{role['id']}"
        G.add_node(rnode, label=role["title"], kind="role", status=role["domain"])
        for cskill in role.get("core_skills", []):
            if cskill in skill_set:
                G.add_edge(f"skill:{cskill}", rnode, relation="CORE_REQUIRED", weight=2)
        for sskill in role.get("secondary_skills", [])[:3]:
            if sskill in skill_set:
                G.add_edge(f"skill:{sskill}", rnode, relation="RECOMMENDED", weight=1)

    # Deterministic 3-column layered layout (Student | Skills | Career Roles)
    pos: Dict[str, tuple[float, float]] = {student_node: (0.10, 0.50)}

    for idx, skill in enumerate(skill_list):
        y = (idx + 1) / (len(skill_list) + 1)
        pos[f"skill:{skill}"] = (0.48, round(y, 4))

    for idx, role in enumerate(roles):
        y = (idx + 1) / (len(roles) + 1)
        pos[f"role:{role['id']}"] = (0.86, round(y, 4))

    nodes = [
        {
            "id": nid,
            "label": data["label"],
            "kind": data["kind"],
            "status": data["status"],
            "x": pos[nid][0],
            "y": pos[nid][1],
        }
        for nid, data in G.nodes(data=True)
    ]
    edges = [
        {
            "source": u,
            "target": v,
            "relation": data["relation"],
            "weight": data["weight"],
        }
        for u, v, data in G.edges(data=True)
    ]

    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "demonstrated_count": sum(1 for item in skill_ledger if item["status"] == "Demonstrated"),
            "claimed_count": sum(1 for item in skill_ledger if item["status"] == "Claimed"),
        },
    }
