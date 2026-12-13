"""
CareerVision — AI-Powered Career Guidance Platform
Main Streamlit Application Entry Point.
"""

from __future__ import annotations

import html
import sys
from pathlib import Path
from typing import Any, Dict, List

APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.db import (
    get_interview_history,
    get_latest_resume_analysis,
    get_recent_activity,
    get_resume_history,
    get_student_profile,
    init_db,
    save_interview_attempt,
    save_resume_analysis,
    save_student_profile,
)
from modules.career_recommender import load_career_roles, recommend_careers
from modules.interview import evaluate_interview_answer, get_questions_for_role
from modules.learning_roadmap import generate_learning_roadmap
from modules.resume_analyzer import UnsupportedFileError, analyze_resume
from modules.skill_gap import analyze_skill_gap
from utils.docx_parser import DOCXParseError
from utils.pdf_parser import PDFParseError
from utils.skill_extractor import get_all_canonical_skills


st.set_page_config(
    page_title="CareerVision | AI Career Guidance",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

CSS_PATH = Path(__file__).resolve().parent / "assets" / "styles.css"

INTEREST_OPTIONS = [
    "Machine Learning",
    "Artificial Intelligence",
    "Data Science",
    "Data Analytics",
    "Data Engineering",
    "Backend Engineering",
    "Web Development",
    "Full Stack",
    "Frontend",
    "Cloud Computing",
    "DevOps",
    "Cybersecurity",
    "NLP",
]


def load_styles() -> None:
    """Inject custom CSS theme from assets/styles.css."""
    if CSS_PATH.exists():
        st.markdown(f"<style>{CSS_PATH.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_badges(items: List[str], variant: str = "default") -> str:
    """Render HTML pill badges safely."""
    cls_map = {
        "default": "cv-badge",
        "match": "cv-badge cv-badge-match",
        "miss": "cv-badge cv-badge-miss",
        "purple": "cv-badge cv-badge-purple",
    }
    cls = cls_map.get(variant, "cv-badge")
    if not items:
        return "<span style='color:#64748B;font-size:0.88rem;'>None detected</span>"
    pills = "".join(f"<span class='{cls}'>{html.escape(item)}</span>" for item in items)
    return f"<div class='cv-badge-wrap'>{pills}</div>"


def get_active_skills(latest_resume: Dict[str, Any] | None) -> List[str]:
    """Combine resume-extracted skills with any extra session-selected skills."""
    resume_skills = latest_resume["extracted"].get("skills", []) if latest_resume else []
    manual_skills = st.session_state.get("manual_skills", [])
    return sorted(set(resume_skills) | set(manual_skills))


def render_hero(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="cv-hero">
            <h1>{html.escape(title)}</h1>
            <p>{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, sub: str) -> None:
    st.markdown(
        f"""
        <div class="cv-card">
            <div class="cv-kpi-label">{html.escape(label)}</div>
            <div class="cv-kpi-value">{html.escape(value)}</div>
            <div class="cv-kpi-sub">{html.escape(sub)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_dashboard(
    profile: Dict[str, Any],
    latest_resume: Dict[str, Any] | None,
    roles: List[Dict[str, Any]],
) -> None:
    render_hero(
        "CareerVision Dashboard",
        "Unified student career readiness overview — resume intelligence, role matching, skill gaps, and interview progress.",
    )

    active_skills = get_active_skills(latest_resume)
    recommendations = recommend_careers(active_skills, profile.get("interests", []), top_n=5)
    top_role = recommendations[0] if recommendations else None
    interviews = get_interview_history(limit=20)
    avg_interview = (
        round(sum(i["overall_score"] for i in interviews) / len(interviews), 1)
        if interviews
        else None
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card(
            "Detected Skills",
            str(len(active_skills)),
            latest_resume["filename"] if latest_resume else "Upload resume to extract",
        )
    with c2:
        render_kpi_card(
            "Top Career Match",
            f"{top_role['match_score']}%" if top_role and active_skills else "—",
            top_role["title"] if top_role and active_skills else "Awaiting skills",
        )
    with c3:
        selected_role_title = profile.get("target_role") or (top_role["title"] if top_role else "Not set")
        selected_role_obj = next((r for r in roles if r["title"] == selected_role_title), roles[0])
        gap = analyze_skill_gap(active_skills, selected_role_obj)
        render_kpi_card(
            "Target Role Readiness",
            f"{gap['match_percentage']}%" if active_skills else "0%",
            f"{selected_role_obj['title']}",
        )
    with c4:
        render_kpi_card(
            "Interview Practice",
            f"{avg_interview}/100" if avg_interview is not None else "No attempts",
            f"{len(interviews)} session(s) logged",
        )

    left_col, right_col = st.columns([1.15, 1.0])

    with left_col:
        st.subheader("Student Profile Summary")
        with st.form("student_profile_form"):
            full_name = st.text_input("Full Name", value=profile.get("full_name", "Student User"))
            col_a, col_b = st.columns(2)
            with col_a:
                degree = st.text_input("Degree / Program", value=profile.get("degree", ""))
            with col_b:
                grad_year = st.text_input("Graduation Year", value=profile.get("graduation_year", "2026"))

            default_interests = [i for i in profile.get("interests", []) if i in INTEREST_OPTIONS]
            interests = st.multiselect(
                "Career Interests",
                options=INTEREST_OPTIONS,
                default=default_interests,
            )

            role_titles = [r["title"] for r in roles]
            current_target = profile.get("target_role")
            target_idx = role_titles.index(current_target) if current_target in role_titles else 0
            target_role = st.selectbox("Target Career Role", options=role_titles, index=target_idx)

            submitted = st.form_submit_button("Save Profile", type="primary")
            if submitted:
                save_student_profile(full_name, degree, grad_year, interests, target_role)
                st.success("Student profile saved to SQLite.")
                st.rerun()

        st.subheader("Career Recommendation Overview")
        if active_skills:
            rec_df = pd.DataFrame(
                [
                    {"Role": r["title"], "Match Score (%)": r["match_score"], "Domain": r["domain"]}
                    for r in recommendations
                ]
            )
            fig = px.bar(
                rec_df.sort_values("Match Score (%)", ascending=True),
                x="Match Score (%)",
                y="Role",
                orientation="h",
                color="Match Score (%)",
                color_continuous_scale=["#60A5FA", "#4F46E5", "#7C3AED"],
                text="Match Score (%)",
            )
            fig.update_layout(
                height=300,
                margin=dict(l=10, r=15, t=10, b=10),
                coloraxis_showscale=False,
                xaxis_range=[0, 100],
                plot_bgcolor="rgba(0,0,0,0)",
            )
            fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
            st.plotly_chart(fig, width="stretch")
        else:
            st.info("Upload your resume in **Resume Analyzer** (or add skills below) to see ranked career matches.")

    with right_col:
        st.subheader("Skill Analysis Overview")
        if latest_resume:
            by_cat = latest_resume["extracted"].get("skills_by_category", {})
            if by_cat:
                cat_df = pd.DataFrame(
                    [{"Category": k, "Skills Count": len(v)} for k, v in by_cat.items()]
                ).sort_values("Skills Count", ascending=False)
                fig_cat = px.bar(
                    cat_df,
                    x="Category",
                    y="Skills Count",
                    color="Category",
                    color_discrete_sequence=["#2563EB", "#4F46E5", "#7C3AED", "#0EA5E9", "#6366F1", "#8B5CF6"],
                )
                fig_cat.update_layout(
                    height=260,
                    margin=dict(l=10, r=10, t=10, b=10),
                    showlegend=False,
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_cat, width="stretch")

            st.markdown("**Active Skills**")
            st.markdown(render_badges(active_skills, "default"), unsafe_allow_html=True)
        else:
            st.info("No resume analyzed yet. Go to **Resume Analyzer** to upload a PDF or DOCX resume.")

        st.markdown("---")
        st.subheader("Recent Activity")
        activities = get_recent_activity(limit=6)
        if activities:
            for act in activities:
                ts = act["created_at"][:19].replace("T", " ")
                st.markdown(f"- **{act['action']}** — {act['details']} `({ts} UTC)`")
        else:
            st.caption("No recent activity recorded yet.")


def page_resume_analyzer(latest_resume: Dict[str, Any] | None) -> None:
    render_hero(
        "Resume Analyzer",
        "Upload a PDF or DOCX resume to extract text, identify technical skills, and parse education, projects, experience, and certifications.",
    )

    col_up, col_hist = st.columns([1.4, 1.0])
    with col_up:
        uploaded = st.file_uploader(
            "Upload Resume (.pdf or .docx)",
            type=["pdf", "docx"],
            help="Text-based PDFs and Word DOCX files are supported.",
        )
        if uploaded is not None:
            if st.button("Analyze Uploaded Resume", type="primary"):
                try:
                    file_bytes = uploaded.getvalue()
                    result = analyze_resume(uploaded.name, file_bytes)
                    save_resume_analysis(
                        filename=result["filename"],
                        file_type=result["file_type"],
                        word_count=result["word_count"],
                        raw_text=result["raw_text"],
                        extracted_data=result["extracted"],
                    )
                    st.success(
                        f"Analyzed **{result['filename']}** ({result['word_count']} words, "
                        f"{len(result['extracted']['skills'])} skills detected)."
                    )
                    st.rerun()
                except (UnsupportedFileError, PDFParseError, DOCXParseError) as err:
                    st.error(str(err))
                except Exception as exc:
                    st.error(f"Unexpected error while processing file: {exc}")

    with col_hist:
        st.markdown("**Recent Resume Uploads**")
        history = get_resume_history(limit=5)
        if history:
            hist_df = pd.DataFrame(
                [
                    {
                        "File": h["filename"],
                        "Type": h["file_type"].upper(),
                        "Words": h["word_count"],
                        "Skills": h["skill_count"],
                    }
                    for h in history
                ]
            )
            st.dataframe(hist_df, width="stretch", hide_index=True)
        else:
            st.caption("No resumes uploaded yet.")

    if latest_resume:
        st.markdown("---")
        ext = latest_resume["extracted"]
        st.subheader(f"Extracted Insights — {latest_resume['filename']}")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Word Count", latest_resume["word_count"])
        m2.metric("Detected Skills", len(ext.get("skills", [])))
        m3.metric("Projects Lines", len(ext.get("projects", [])))
        m4.metric("Certifications", len(ext.get("certifications", [])))

        st.markdown("### Identified Skills by Category")
        by_cat = ext.get("skills_by_category", {})
        if by_cat:
            cols = st.columns(2)
            for idx, (cat, skill_list) in enumerate(by_cat.items()):
                with cols[idx % 2]:
                    st.markdown(f"**{cat}**")
                    st.markdown(render_badges(skill_list, "default"), unsafe_allow_html=True)
        else:
            st.warning("No skills from the taxonomy matched this resume text.")

        with st.expander("Supplement Skills Manually (Optional)", expanded=False):
            manual = st.multiselect(
                "Add skills not explicitly named in your resume",
                options=get_all_canonical_skills(),
                default=st.session_state.get("manual_skills", []),
            )
            if st.button("Apply Additional Skills"):
                st.session_state["manual_skills"] = manual
                st.success(f"Added {len(manual)} supplemental skill(s) to your active session.")
                st.rerun()

        sec1, sec2 = st.columns(2)
        with sec1:
            st.markdown("### Education")
            edu = ext.get("education", [])
            if edu:
                for line in edu:
                    st.markdown(f"- {line}")
            else:
                st.caption("No explicit education section detected.")

            st.markdown("### Experience & Internships")
            exp = ext.get("experience", [])
            if exp:
                for line in exp:
                    st.markdown(f"- {line}")
            else:
                st.caption("No explicit experience section detected.")

        with sec2:
            st.markdown("### Projects")
            proj = ext.get("projects", [])
            if proj:
                for line in proj:
                    st.markdown(f"- {line}")
            else:
                st.caption("No explicit projects section detected.")

            st.markdown("### Certifications")
            certs = ext.get("certifications", [])
            if certs:
                for line in certs:
                    st.markdown(f"- {line}")
            else:
                st.caption("No explicit certifications detected.")

        contacts = ext.get("contacts", {})
        if any(contacts.values()):
            st.caption(
                " | ".join(f"{k.title()}: {v}" for k, v in contacts.items() if v)
            )

        with st.expander("View Raw Extracted Resume Text"):
            st.text_area("Extracted Text", value=latest_resume["raw_text"], height=260, disabled=True)


def page_career_recommendations(
    profile: Dict[str, Any],
    latest_resume: Dict[str, Any] | None,
    roles: List[Dict[str, Any]],
) -> None:
    render_hero(
        "Career Recommendations",
        "Top 5 suitable career paths ranked transparently using weighted skill overlap, interest alignment, and TF-IDF similarity.",
    )

    active_skills = get_active_skills(latest_resume)
    if not active_skills:
        st.warning("No skills detected yet. Upload a resume in **Resume Analyzer** or select temporary skills below to preview recommendations.")
        preview_skills = st.multiselect("Preview with skills", options=get_all_canonical_skills())
        active_skills = preview_skills

    if not active_skills:
        return

    recs = recommend_careers(active_skills, profile.get("interests", []), top_n=5)

    chart_df = pd.DataFrame(
        [{"Career Role": r["title"], "Match Score (%)": r["match_score"]} for r in recs]
    ).sort_values("Match Score (%)", ascending=True)
    fig = px.bar(
        chart_df,
        x="Match Score (%)",
        y="Career Role",
        orientation="h",
        color="Match Score (%)",
        color_continuous_scale=["#3B82F6", "#6366F1", "#7C3AED"],
        text="Match Score (%)",
    )
    fig.update_layout(height=280, xaxis_range=[0, 100], coloraxis_showscale=False, margin=dict(l=10, r=20, t=10, b=10))
    fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
    st.plotly_chart(fig, width="stretch")

    st.caption(
        "Methodology: Scores combine weighted core/secondary skill coverage (70–82%), stated interest alignment (15%), "
        "and TF-IDF cosine similarity (15–18%). No fabricated supervised ML claims are made."
    )

    for rank, rec in enumerate(recs, start=1):
        with st.container(border=True):
            top_l, top_r = st.columns([3, 1])
            with top_l:
                st.markdown(f"### #{rank}. {rec['title']}  `{rec['domain']}`")
                st.write(rec["description"])
            with top_r:
                st.metric("Overall Match", f"{rec['match_score']}%")
                st.caption(f"Skill Fit: {rec['weighted_skill_pct']}% | Text Sim: {rec['tfidf_similarity_pct']}%")

            st.info(f"**Why recommended:** {rec['explanation']}")

            col_m, col_g = st.columns(2)
            with col_m:
                st.markdown("**Matching Skills**")
                st.markdown(render_badges(rec["matching_skills"], "match"), unsafe_allow_html=True)
            with col_g:
                st.markdown("**Missing Skills (Core first)**")
                st.markdown(render_badges(rec["missing_skills"], "miss"), unsafe_allow_html=True)

            if st.button(f"Set '{rec['title']}' as Target Role", key=f"set_target_{rec['id']}"):
                save_student_profile(
                    profile["full_name"],
                    profile["degree"],
                    profile["graduation_year"],
                    profile["interests"],
                    rec["title"],
                )
                st.success(f"Target role updated to {rec['title']}.")
                st.rerun()


def page_skill_gap(
    profile: Dict[str, Any],
    latest_resume: Dict[str, Any] | None,
    roles: List[Dict[str, Any]],
) -> None:
    render_hero(
        "Skill Gap Analyzer",
        "Compare your current skill profile against a target career role and prioritize what to learn next.",
    )

    role_titles = [r["title"] for r in roles]
    default_role = profile.get("target_role")
    idx = role_titles.index(default_role) if default_role in role_titles else 0
    selected_title = st.selectbox("Select Career Role to Analyze", options=role_titles, index=idx)
    selected_role = next(r for r in roles if r["title"] == selected_title)

    active_skills = get_active_skills(latest_resume)
    gap = analyze_skill_gap(active_skills, selected_role)

    c1, c2, c3 = st.columns(3)
    c1.metric("Weighted Skill Match", f"{gap['match_percentage']}%")
    c2.metric("Overall Coverage", f"{gap['coverage_percentage']}%")
    c3.metric("Core Skills Met", f"{gap['core_match_count']} / {gap['core_total_count']}")

    st.progress(min(1.0, gap["match_percentage"] / 100.0))

    col_chart, col_lists = st.columns([1, 1.3])
    with col_chart:
        matched_count = len(gap["matched_core"]) + len(gap["matched_secondary"])
        missing_count = len(gap["missing_core"]) + len(gap["missing_secondary"])
        fig = go.Figure(
            data=[
                go.Pie(
                    labels=["Existing Skills", "Missing Core", "Missing Recommended"],
                    values=[matched_count, len(gap["missing_core"]), len(gap["missing_secondary"])],
                    hole=0.55,
                    marker_colors=["#10B981", "#EF4444", "#F59E0B"],
                )
            ]
        )
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig, width="stretch")

    with col_lists:
        st.markdown("#### Existing Skills for This Role")
        if gap["categorized_existing"]:
            for cat, skills in gap["categorized_existing"].items():
                st.markdown(f"**{cat}**")
                st.markdown(render_badges(skills, "match"), unsafe_allow_html=True)
        else:
            st.info("None of the required skills for this role are currently in your active profile.")

        st.markdown("#### Missing Skills by Category")
        if gap["categorized_missing"]:
            for cat, skills in gap["categorized_missing"].items():
                st.markdown(f"**{cat}**")
                st.markdown(render_badges(skills, "miss"), unsafe_allow_html=True)
        else:
            st.success("You cover all listed skills for this role!")

    st.markdown("---")
    st.subheader("Prioritized Learning Queue")
    if gap["prioritized_gaps"]:
        gap_df = pd.DataFrame(gap["prioritized_gaps"])
        gap_df.columns = ["Skill", "Priority", "Category", "Rationale"]
        st.dataframe(gap_df, width="stretch", hide_index=True)
    else:
        st.success("No missing skills remaining for this role.")


def page_learning_roadmap(
    profile: Dict[str, Any],
    latest_resume: Dict[str, Any] | None,
    roles: List[Dict[str, Any]],
) -> None:
    render_hero(
        "Personalized Learning Roadmap",
        "Stage-by-stage courses, hands-on projects, and certifications tailored to close your missing skills.",
    )

    role_titles = [r["title"] for r in roles]
    default_role = profile.get("target_role")
    idx = role_titles.index(default_role) if default_role in role_titles else 0
    selected_title = st.selectbox("Target Career Roadmap", options=role_titles, index=idx)
    selected_role = next(r for r in roles if r["title"] == selected_title)

    active_skills = get_active_skills(latest_resume)
    roadmap = generate_learning_roadmap(active_skills, selected_role)

    stage_labels = {
        "beginner": ("Stage 1: Beginner Foundations", "Build core fundamentals and essential tooling."),
        "intermediate": ("Stage 2: Intermediate Applied Practice", "Apply core frameworks through real projects."),
        "advanced": ("Stage 3: Advanced & Certifications", "Production readiness, specialization, and credentials."),
    }

    for stage_key in ("beginner", "intermediate", "advanced"):
        heading, desc = stage_labels[stage_key]
        st.subheader(heading)
        st.caption(desc)
        items = roadmap.get(stage_key, [])
        if not items:
            st.info("No items listed for this stage.")
            continue

        for item in items:
            with st.container(border=True):
                c1, c2 = st.columns([3.2, 1])
                with c1:
                    st.markdown(f"**{item['title']}**  `{item['type']}`")
                    if item["missing_targets"]:
                        st.markdown(
                            "Addresses missing skills: "
                            + render_badges(item["missing_targets"], "purple"),
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            "Covers skills you already have: "
                            + render_badges(item["skills"], "match"),
                            unsafe_allow_html=True,
                        )
                with c2:
                    if item["status"] == "Recommended":
                        st.warning("Recommended")
                    else:
                        st.success("Mastered / Review")


def page_ai_interview(
    profile: Dict[str, Any],
    latest_resume: Dict[str, Any] | None,
    roles: List[Dict[str, Any]],
) -> None:
    render_hero(
        "AI Interview Practice",
        "Practice role-specific technical questions and receive structured feedback on relevance, completeness, and clarity.",
    )

    role_titles = [r["title"] for r in roles]
    default_role = profile.get("target_role")
    idx = role_titles.index(default_role) if default_role in role_titles else 0
    selected_title = st.selectbox("Interview Role", options=role_titles, index=idx)
    selected_role = next(r for r in roles if r["title"] == selected_title)

    resume_projects = latest_resume["extracted"].get("projects", []) if latest_resume else []
    questions = get_questions_for_role(selected_role, resume_projects=resume_projects)

    q_labels = [f"[{q['difficulty']}] {q['question']}" for q in questions]
    selected_q_idx = st.selectbox("Select Interview Question", options=list(range(len(questions))), format_func=lambda i: q_labels[i])
    q_obj = questions[selected_q_idx]

    st.info(f"**Question ({q_obj['difficulty']}):** {q_obj['question']}")

    answer = st.text_area(
        "Your Answer",
        height=180,
        placeholder="Write a clear, structured explanation covering key concepts, reasoning, and an example...",
    )

    if st.button("Evaluate Response", type="primary"):
        evaluation = evaluate_interview_answer(q_obj, answer, selected_role["title"])
        if answer.strip():
            save_interview_attempt(
                role_title=selected_role["title"],
                question=q_obj["question"],
                answer=answer.strip(),
                overall_score=evaluation["overall_score"],
                evaluation=evaluation,
            )

        st.caption(f"Evaluation Engine: {evaluation['mode']} | Word Count: {evaluation['word_count']}")
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Overall", f"{evaluation['overall_score']}/100")
        s2.metric("Relevance", f"{evaluation['relevance_score']}/100")
        s3.metric("Completeness", f"{evaluation['completeness_score']}/100")
        s4.metric("Clarity", f"{evaluation['clarity_score']}/100")

        st.markdown("#### Constructive Feedback")
        for tip in evaluation["feedback"]:
            st.markdown(f"- {tip}")

        fc1, fc2 = st.columns(2)
        with fc1:
            st.markdown("**Key Concepts Covered**")
            st.markdown(render_badges(evaluation["covered_concepts"], "match"), unsafe_allow_html=True)
        with fc2:
            st.markdown("**Concepts to Strengthen**")
            st.markdown(render_badges(evaluation["missed_concepts"], "miss"), unsafe_allow_html=True)

    st.markdown("---")
    st.subheader("Recent Interview Attempts")
    history = get_interview_history(limit=5)
    if history:
        for item in history:
            ts = item["created_at"][:19].replace("T", " ")
            with st.expander(f"{item['role_title']} — {item['overall_score']:.0f}/100 ({ts} UTC)"):
                st.markdown(f"**Q:** {item['question']}")
                st.markdown(f"**Your Answer:** {item['answer']}")
    else:
        st.caption("No interview attempts saved yet.")


def main() -> None:
    init_db()
    load_styles()

    profile = get_student_profile()
    latest_resume = get_latest_resume_analysis()
    roles = load_career_roles()

    with st.sidebar:
        st.markdown(
            """
            <div class="cv-sidebar-brand">
                <h2>CareerVision</h2>
                <span>AI Career Guidance Platform</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        page = st.radio(
            "Navigation",
            options=[
                "Dashboard",
                "Resume Analyzer",
                "Career Recommendation",
                "Skill Gap Analyzer",
                "Learning Roadmap",
                "AI Interview",
            ],
            label_visibility="collapsed",
        )

        st.markdown("---")
        st.markdown("**Active Student**")
        st.write(profile.get("full_name", "Student User"))
        st.caption(f"{profile.get('degree', '')} • Class of {profile.get('graduation_year', '')}")

        active_skills = get_active_skills(latest_resume)
        if latest_resume:
            st.success(f"Resume: {latest_resume['filename']} ({len(active_skills)} skills)")
        else:
            st.warning("No resume uploaded yet")

    if page == "Dashboard":
        page_dashboard(profile, latest_resume, roles)
    elif page == "Resume Analyzer":
        page_resume_analyzer(latest_resume)
    elif page == "Career Recommendation":
        page_career_recommendations(profile, latest_resume, roles)
    elif page == "Skill Gap Analyzer":
        page_skill_gap(profile, latest_resume, roles)
    elif page == "Learning Roadmap":
        page_learning_roadmap(profile, latest_resume, roles)
    elif page == "AI Interview":
        page_ai_interview(profile, latest_resume, roles)


if __name__ == "__main__":
    main()
