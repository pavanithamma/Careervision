"""
Unified Performance Analytics module.

Keeps distinct competency dimensions strictly separated (Career Alignment,
Skill Proficiency, Interview Score, Coding Score, Communication Feedback,
and Session Integrity Events) without conflating them into an arbitrary single index.
"""

from __future__ import annotations

from typing import Any, Dict, List


def compute_unified_analytics(
    recommendations: List[Dict[str, Any]],
    skill_ledger: List[Dict[str, Any]],
    interview_sessions: List[Dict[str, Any]],
    interview_attempts: List[Dict[str, Any]],
    coding_submissions: List[Dict[str, Any]],
    proctoring_events: List[Dict[str, Any]],
    learning_progress: Dict[str, bool],
) -> Dict[str, Any]:
    """Assemble separated performance scorecards and evidence timelines."""
    top_career = recommendations[0] if recommendations else None
    career_alignment = top_career["match_score"] if top_career else 0.0

    demonstrated = [s for s in skill_ledger if s["status"] == "Demonstrated"]
    claimed = [s for s in skill_ledger if s["status"] == "Claimed"]
    skill_proficiency_pct = (
        round((len(demonstrated) / len(skill_ledger)) * 100.0, 1) if skill_ledger else 0.0
    )

    # Combine conversational interview sessions + single attempts cleanly
    session_scores = [s["overall_score"] for s in interview_sessions if s["overall_score"] > 0]
    attempt_scores = [a["overall_score"] for a in interview_attempts if a["overall_score"] > 0]
    all_int_scores = session_scores + attempt_scores
    interview_avg = round(sum(all_int_scores) / len(all_int_scores), 1) if all_int_scores else None

    comm_scores = [
        s["summary"].get("metrics", {}).get("communication")
        for s in interview_sessions
        if s.get("summary", {}).get("metrics", {}).get("communication") is not None
    ]
    communication_avg = round(sum(comm_scores) / len(comm_scores), 1) if comm_scores else None

    accepted = [sub for sub in coding_submissions if sub["status"] == "Accepted"]
    unique_solved = len({sub["problem_id"] for sub in accepted})
    if coding_submissions:
        pass_ratios = [
            (sub["passed_count"] / sub["total_count"]) * 100.0
            for sub in coding_submissions
            if sub["total_count"] > 0
        ]
        coding_avg = round(sum(pass_ratios) / len(pass_ratios), 1) if pass_ratios else 0.0
    else:
        coding_avg = None

    high_flags = sum(1 for e in proctoring_events if e["severity"] in ("warning", "high"))
    info_flags = sum(1 for e in proctoring_events if e["severity"] == "info")

    completed_learning = sum(1 for v in learning_progress.values() if v)
    total_learning = len(learning_progress)

    # Chronological score trends across attempts for Performance Over Time visualization
    completed_sessions = [s for s in reversed(interview_sessions) if s.get("overall_score", 0) > 0]
    interview_trend = [
        {
            "attempt": f"Int #{idx + 1}",
            "score": round(float(s["overall_score"]), 1),
            "mode": s.get("mode", "Interview"),
            "date": (s.get("created_at") or "")[:10],
        }
        for idx, s in enumerate(completed_sessions)
    ]

    coding_trend = [
        {
            "attempt": f"DSA #{idx + 1}",
            "pass_rate": round((sub["passed_count"] / max(1, sub["total_count"])) * 100.0, 1),
            "problem": sub.get("problem_title", "DSA"),
            "date": (sub.get("created_at") or "")[:10],
        }
        for idx, sub in enumerate(reversed(coding_submissions))
    ]

    return {
        "scorecards": {
            "career_alignment": {
                "score": career_alignment,
                "label": top_career["title"] if top_career else "No target role",
                "note": "Alignment between skills/interests/work-style and target career profile.",
            },
            "skill_proficiency": {
                "score": skill_proficiency_pct,
                "demonstrated_count": len(demonstrated),
                "claimed_count": len(claimed),
                "note": "Share of tracked skills backed by quiz, interview, or DSA evidence.",
            },
            "interview_score": {
                "score": interview_avg,
                "sessions_count": len(all_int_scores),
                "note": "Average technical/behavioral interview evaluation score.",
            },
            "coding_score": {
                "score": coding_avg,
                "problems_solved": unique_solved,
                "submissions_count": len(coding_submissions),
                "note": "Average test-case pass rate across DSA submissions.",
            },
            "communication_feedback": {
                "score": communication_avg,
                "note": "Clarity & structure across multi-turn interview responses.",
            },
            "session_integrity": {
                "review_events": high_flags,
                "total_events": len(proctoring_events),
                "info_events": info_flags,
                "note": "Observable browser/camera/audio events for human review (not a cheating verdict).",
            },
        },
        "trends": {
            "interview_trend": interview_trend,
            "coding_trend": coding_trend,
        },
        "learning_summary": {
            "completed_items": completed_learning,
            "tracked_items": total_learning,
        },
    }
