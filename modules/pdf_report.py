"""
Downloadable PDF Career-Readiness Report generator using PyMuPDF (pymupdf).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

import pymupdf


def generate_readiness_pdf(
    user: Dict[str, Any],
    profile: Dict[str, Any],
    analytics: Dict[str, Any],
    recommendations: List[Dict[str, Any]],
    skill_ledger: List[Dict[str, Any]],
    roadmap: Dict[str, Any],
) -> bytes:
    """Render a clean multi-section PDF Career-Readiness Report and return PDF bytes."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)  # A4
    y = 48.0
    margin_x = 46.0
    max_width = 503.0

    def ensure_space(needed: float = 36.0) -> None:
        nonlocal page, y
        if y + needed > 790.0:
            page = doc.new_page(width=595, height=842)
            y = 48.0

    def draw_heading(text: str, size: float = 13.0, color=(0.12, 0.23, 0.54)) -> None:
        nonlocal y
        ensure_space(28.0)
        y += 6.0
        page.insert_text((margin_x, y), text, fontsize=size, fontname="helv", color=color)
        y += 6.0
        page.draw_line((margin_x, y), (margin_x + max_width, y), color=(0.82, 0.85, 0.92), width=0.8)
        y += 14.0

    def draw_line(text: str, size: float = 10.0, color=(0.15, 0.2, 0.28), indent: float = 0.0) -> None:
        nonlocal y
        # Wrap cleanly at ~88 chars
        words = text.split()
        lines: List[str] = []
        cur = ""
        for w in words:
            if len(cur) + len(w) + 1 <= 86:
                cur = f"{cur} {w}".strip()
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if not lines:
            lines = [""]
        for ln in lines:
            ensure_space(16.0)
            page.insert_text((margin_x + indent, y), ln, fontsize=size, fontname="helv", color=color)
            y += 14.0

    # Header Banner
    page.draw_rect((0, 0, 595, 84), color=None, fill=(0.18, 0.25, 0.68))
    page.insert_text((margin_x, 36), "CareerVision — Career-Readiness Report", fontsize=18, fontname="helv", color=(1, 1, 1))
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    page.insert_text(
        (margin_x, 58),
        f"Student: {profile.get('full_name') or user.get('full_name')} ({user.get('email')})  |  Generated: {gen_ts}",
        fontsize=9.5,
        fontname="helv",
        color=(0.88, 0.92, 1.0),
    )
    y = 108.0

    # 1. Profile Summary
    draw_heading("1. Student Profile")
    draw_line(f"Degree / Program: {profile.get('degree') or 'Not specified'}  |  Graduation Year: {profile.get('graduation_year') or 'Not specified'}")
    draw_line(f"Target Career Role: {profile.get('target_role') or 'Not selected'}")
    draw_line(f"Career Interests: {', '.join(profile.get('interests', [])) or 'None specified'}")

    # 2. Separated Competency Scorecards
    draw_heading("2. Competency Scorecards (Unconflated Metrics)")
    sc = analytics.get("scorecards", {})
    ca = sc.get("career_alignment", {})
    sp = sc.get("skill_proficiency", {})
    iv = sc.get("interview_score", {})
    cd = sc.get("coding_score", {})
    cm = sc.get("communication_feedback", {})
    si = sc.get("session_integrity", {})

    draw_line(f"• Career Alignment: {ca.get('score', 0)}% ({ca.get('label', '')})", indent=8)
    draw_line(f"• Verified Skill Ratio: {sp.get('score', 0)}% ({sp.get('demonstrated_count', 0)} demonstrated / {sp.get('claimed_count', 0)} claimed)", indent=8)
    draw_line(f"• AI Interview Average: {iv.get('score') if iv.get('score') is not None else 'N/A'} ({iv.get('sessions_count', 0)} session(s))", indent=8)
    draw_line(f"• DSA Coding Pass Rate: {cd.get('score') if cd.get('score') is not None else 'N/A'} ({cd.get('problems_solved', 0)} solved)", indent=8)
    draw_line(f"• Communication Clarity: {cm.get('score') if cm.get('score') is not None else 'N/A'}", indent=8)
    draw_line(f"• Session Integrity Review Flags: {si.get('review_events', 0)} flag(s) across {si.get('total_events', 0)} event(s)", indent=8)

    # 3. Top Career Recommendations
    draw_heading("3. Top Career Recommendations")
    if recommendations:
        for idx, rec in enumerate(recommendations[:5], start=1):
            draw_line(f"{idx}. {rec['title']} — {rec['match_score']}% match", size=10.5)
            draw_line(f"   Matched: {', '.join(rec.get('matching_skills', [])[:6]) or 'None'} | Missing Core: {', '.join(rec.get('missing_core', [])[:4]) or 'None'}", size=9.0, color=(0.35, 0.4, 0.48), indent=10)
    else:
        draw_line("No career recommendations generated yet.")

    # 4. Claimed vs. Demonstrated Skills
    draw_heading("4. Skill Evidence Ledger")
    demo = [f"{s['skill']} ({s['proficiency']}, {s['confidence']}%)" for s in skill_ledger if s["status"] == "Demonstrated"]
    claimed = [s["skill"] for s in skill_ledger if s["status"] != "Demonstrated"]
    draw_line(f"Demonstrated Skills ({len(demo)}): {', '.join(demo[:12]) or 'None verified yet'}", indent=6)
    draw_line(f"Claimed / In-Progress ({len(claimed)}): {', '.join(claimed[:15]) or 'None'}", indent=6)

    # 5. 4-Week Learning Roadmap
    draw_heading("5. Personalized 4-Week Learning Plan")
    for wk in roadmap.get("weekly_plan", []):
        draw_line(f"{wk['week']} ({wk['focus']}): {'; '.join(wk['tasks'])}", indent=6)

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
