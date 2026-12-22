"""
AI Interview Practice & Conversational Interviewer module.

Evidence-Aware Adaptive Question Engine:
1. Cross-session memory: reads the student's past interview transcripts to avoid
   repeating already-answered questions and to surface missed concepts for remediation.
2. Skill-priority ordering: prioritizes Claimed (unverified) resume skills and
   weak concepts over already-Demonstrated skills.
3. Multi-angle resume project questioning: rotates across Architecture, Debugging/Failure,
   Scaling/Latency, and Evaluation/Testing angles across all projects on the resume.
4. Multi-variant scenario questions per skill + optional OpenAI/Ollama refinement.
"""

from __future__ import annotations

import json
import random
import re
from typing import Any, Dict, List

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from utils.llm_client import call_configured_llm_json, has_configured_llm


GENERAL_INTERVIEW_BANK: Dict[str, List[Dict[str, Any]]] = {
    "HR": [
        {
            "question": "Tell me about a time you disagreed with a teammate or group member on a project. How did you handle the discussion, and what did you decide in the end?",
            "difficulty": "Behavioral",
            "focus_guide": "Cover: (1) the disagreement, (2) how you listened and compared options, and (3) the final outcome.",
            "expected_concepts": ["situation", "listening", "compromise", "data", "collaboration", "outcome", "learned"],
        },
        {
            "question": "Why does this role interest you, and which specific project or skill from your studies makes you a good fit for it?",
            "difficulty": "HR",
            "focus_guide": "Connect one concrete project or skill you worked on to what this role does day to day.",
            "expected_concepts": ["interest", "project", "skills", "learning", "impact", "growth", "team"],
        },
        {
            "question": "What is one technical skill you are currently trying to improve, and what concrete steps or projects are you using to master it?",
            "difficulty": "HR",
            "focus_guide": "Be honest about one gap, explain how you are practicing it, and mention measurable progress.",
            "expected_concepts": ["skill", "practice", "project", "feedback", "progress", "goal"],
        },
    ],
    "Behavioral": [
        {
            "question": "Describe a project where a bug or failure happened right before a deadline. How did you find the root cause and fix it in time?",
            "difficulty": "STAR",
            "focus_guide": "Walk through: (1) what broke, (2) how you debugged it, and (3) what you changed to prevent it next time.",
            "expected_concepts": ["root cause", "debug", "logs", "testing", "priority", "communication", "fix", "lesson"],
        },
        {
            "question": "Tell me about a time you had to pick up a brand-new tool or framework quickly to finish a project. How did you learn it and apply it?",
            "difficulty": "STAR",
            "focus_guide": "Explain how you broke down learning the tool, tested it, and delivered the final result.",
            "expected_concepts": ["documentation", "prototype", "practice", "mentor", "delivered", "applied"],
        },
        {
            "question": "Share an example of feedback you received on your code or project that was hard to hear. How did you respond and what changed?",
            "difficulty": "STAR",
            "focus_guide": "Focus on how you separated ego from the technical feedback and improved the work.",
            "expected_concepts": ["feedback", "improve", "refactor", "testing", "collaboration", "outcome"],
        },
    ],
}


# Multiple distinct scenario-based variants per skill so repeated sessions test new angles
SKILL_QUESTION_BANK: Dict[str, List[Dict[str, Any]]] = {
    "PyTorch": [
        {
            "question": "In PyTorch, what changes when you switch a model from training mode (`model.train()`) to evaluation mode (`model.eval()` with `torch.no_grad()`), and what goes wrong if you forget to switch during testing?",
            "difficulty": "Skill-Adaptive (PyTorch)",
            "focus_guide": "Mention how Dropout, BatchNorm, and gradient memory behave differently during training vs. testing.",
            "expected_concepts": ["dropout", "batchnorm", "autograd", "gradients", "memory", "inference"],
        },
        {
            "question": "Suppose your PyTorch training loss stays flat or becomes `NaN` after a few batches. How do you debug what is happening with learning rate, gradients, and data normalization?",
            "difficulty": "Skill-Adaptive (PyTorch)",
            "focus_guide": "Discuss checking input data/labels, lowering learning rate, gradient clipping, and inspecting loss/gradients.",
            "expected_concepts": ["learning rate", "gradient", "clipping", "normalization", "nan", "loss", "batch"],
        },
    ],
    "RAG": [
        {
            "question": "Suppose you are building a RAG (Retrieval-Augmented Generation) Q&A assistant over long PDF documents, and it keeps giving incomplete or made-up answers. How would you improve document chunking, search retrieval, and answer verification?",
            "difficulty": "Skill-Adaptive (RAG)",
            "focus_guide": "Cover: (1) chunk size/overlap, (2) retrieval quality (e.g., embeddings + keywords), and (3) checking answers against retrieved context.",
            "expected_concepts": ["chunking", "embedding", "vector", "retrieval", "context", "hallucination", "evaluation"],
        },
        {
            "question": "In a RAG system, how do you know whether a bad answer was caused by the *retriever* failing to find the right document chunk versus the *LLM* misreading the chunk?",
            "difficulty": "Skill-Adaptive (RAG)",
            "focus_guide": "Explain separating retrieval metrics (recall@k / precision) from generation faithfulness checks.",
            "expected_concepts": ["retrieval", "recall", "precision", "context", "faithfulness", "prompt", "evaluation"],
        },
    ],
    "FastAPI": [
        {
            "question": "In a FastAPI backend, how does FastAPI validate incoming JSON data automatically, and why can running a slow blocking task inside an `async def` route freeze other users' requests?",
            "difficulty": "Skill-Adaptive (FastAPI)",
            "focus_guide": "Explain Pydantic validation, how the async event loop works, and how you handle slow/blocking work safely.",
            "expected_concepts": ["pydantic", "event loop", "blocking", "async", "validation", "dependency"],
        },
        {
            "question": "How do you structure a FastAPI endpoint when an operation takes 15 seconds (like parsing a large file or running an ML model) so the HTTP request doesn't time out?",
            "difficulty": "Skill-Adaptive (FastAPI)",
            "focus_guide": "Discuss background tasks/queues, returning a job ID for status polling, and proper status codes.",
            "expected_concepts": ["background", "queue", "timeout", "status", "async", "worker", "polling"],
        },
    ],
    "XGBoost": [
        {
            "question": "Suppose you are predicting customer churn from a CSV table of user numbers and categories. Why is XGBoost usually a better starting point than a neural network here, and how do you stop XGBoost from overfitting?",
            "difficulty": "Skill-Adaptive (XGBoost)",
            "focus_guide": "Discuss tabular strengths plus 2–3 regularization controls (e.g., max_depth, learning_rate, early stopping).",
            "expected_concepts": ["gradient boosting", "max_depth", "learning_rate", "regularization", "subsample", "early stopping"],
        },
        {
            "question": "In gradient boosting (XGBoost), how do `learning_rate` and `n_estimators` trade off against each other, and how does `early_stopping_rounds` use a validation set?",
            "difficulty": "Skill-Adaptive (XGBoost)",
            "focus_guide": "Explain smaller learning rate needing more trees for better generalization, and stopping when validation loss stops improving.",
            "expected_concepts": ["learning_rate", "trees", "validation", "early stopping", "overfitting", "generalization"],
        },
    ],
    "SQL": [
        {
            "question": "A SQL query joining two multi-million-row tables takes 20 seconds to run. What steps would you take to speed it up, and why shouldn't you simply put an index on every column?",
            "difficulty": "Skill-Adaptive (SQL)",
            "focus_guide": "Mention checking the query plan (EXPLAIN), filtering/indexing join keys, and the write/storage cost of too many indexes.",
            "expected_concepts": ["index", "explain", "join", "write overhead", "scan", "partition", "filter"],
        },
        {
            "question": "In SQL, when would you use a Common Table Expression (CTE) or a window function (`ROW_NUMBER()`, `LAG()`) instead of a standard `GROUP BY`?",
            "difficulty": "Skill-Adaptive (SQL)",
            "focus_guide": "Explain that `GROUP BY` collapses rows, whereas window functions compute rankings or running totals while keeping individual rows.",
            "expected_concepts": ["window", "partition", "group by", "cte", "row_number", "aggregate", "readability"],
        },
    ],
    "Docker": [
        {
            "question": "Why does the order of lines in a Dockerfile affect build speed, and how does a multi-stage Docker build reduce the final container size?",
            "difficulty": "Skill-Adaptive (Docker)",
            "focus_guide": "Explain Docker layer caching (dependencies before source code) and keeping build tools out of the final image.",
            "expected_concepts": ["layers", "cache", "multi-stage", "image size", "requirements", "runtime"],
        },
        {
            "question": "Your app runs fine inside Docker on your laptop, but crashes in production because it cannot connect to the database container. How do you configure networking and environment variables cleanly?",
            "difficulty": "Skill-Adaptive (Docker)",
            "focus_guide": "Mention Docker Compose service DNS names (not localhost), env vars/secrets, and healthchecks.",
            "expected_concepts": ["network", "localhost", "environment", "compose", "healthcheck", "logs"],
        },
    ],
    "React": [
        {
            "question": "If a React dashboard starts feeling laggy whenever a user types in a search box or filters a large list, how do you diagnose and fix unnecessary component re-renders?",
            "difficulty": "Skill-Adaptive (React)",
            "focus_guide": "Cover keeping state local, memoization (`React.memo`/`useMemo`), stable keys, and debouncing/API caching.",
            "expected_concepts": ["state", "memo", "useeffect", "dependencies", "key", "re-render", "caching"],
        },
        {
            "question": "What bugs happen in React if you forget to clean up an interval or event listener inside `useEffect`, or if you omit items from its dependency array?",
            "difficulty": "Skill-Adaptive (React)",
            "focus_guide": "Explain memory leaks/duplicate listeners on re-mount and stale closures reading outdated state.",
            "expected_concepts": ["cleanup", "memory leak", "stale", "dependency", "useeffect", "state"],
        },
    ],
    "Python": [
        {
            "question": "When processing a 10 GB log file in Python, why is a generator better than building a full list in memory? Also, when would you use `asyncio` vs. `multiprocessing`?",
            "difficulty": "Skill-Adaptive (Python)",
            "focus_guide": "Compare lazy iteration vs. loading all items into RAM, and I/O-bound vs. CPU-bound tasks under the GIL.",
            "expected_concepts": ["lazy", "memory", "iterator", "gil", "multiprocessing", "asyncio", "i/o"],
        },
        {
            "question": "Why is checking `if x in my_set:` much faster than `if x in my_list:` for 1 million items, and why can mutable default arguments like `def f(items=[]):` cause subtle bugs?",
            "difficulty": "Skill-Adaptive (Python)",
            "focus_guide": "Compare O(1) hash lookup vs. O(n) linear scan, and explain that default mutable objects are shared across calls.",
            "expected_concepts": ["hash", "o(1)", "o(n)", "set", "list", "mutable", "default"],
        },
    ],
    "Machine Learning": [
        {
            "question": "Suppose your model gets 99% accuracy on a fraud dataset where only 1% of transactions are fraud. Why is 99% accuracy misleading here, and how should you train and evaluate the model instead?",
            "difficulty": "Skill-Adaptive (Machine Learning)",
            "focus_guide": "Explain Precision/Recall/F1, handling class imbalance without leaking test data, and using proper cross-validation.",
            "expected_concepts": ["pipeline", "train", "test", "cross-validation", "precision", "recall", "f1", "leakage"],
        },
        {
            "question": "Once an ML model is deployed in production, how can 'data drift' silently ruin its predictions over time even if the code never changed?",
            "difficulty": "Skill-Adaptive (Machine Learning)",
            "focus_guide": "Explain that live input distributions shift away from training data, requiring monitoring and periodic retraining.",
            "expected_concepts": ["drift", "distribution", "monitoring", "retrain", "accuracy", "baseline", "feedback"],
        },
    ],
    "Scikit-learn": [
        {
            "question": "In Scikit-learn, what goes wrong if you run `StandardScaler().fit_transform(X)` on the full dataset BEFORE splitting into train and test sets, and how does `Pipeline` fix it?",
            "difficulty": "Skill-Adaptive (Scikit-learn)",
            "focus_guide": "Explain data leakage from test statistics into training and how `Pipeline` fits only on training folds.",
            "expected_concepts": ["pipeline", "leakage", "fit", "transform", "cross-validation", "reproducibility"],
        },
    ],
    "Transformers": [
        {
            "question": "In plain terms, what does self-attention let a Transformer model do when reading a sentence, and why do we still need positional encoding?",
            "difficulty": "Skill-Adaptive (Transformers)",
            "focus_guide": "Explain how tokens attend to related words regardless of distance, and why word order would be lost without positions.",
            "expected_concepts": ["attention", "query", "key", "value", "positional", "sequence", "context"],
        },
    ],
    "Vector Databases": [
        {
            "question": "When searching across 5 million text embeddings, why do vector databases use approximate nearest neighbor indexes (like HNSW) instead of comparing the query against every single vector?",
            "difficulty": "Skill-Adaptive (Vector Databases)",
            "focus_guide": "Explain the speed vs. recall trade-off between exact brute-force similarity and graph/index-based search.",
            "expected_concepts": ["hnsw", "recall", "latency", "embedding", "similarity", "index", "trade-off"],
        },
    ],
    "Java": [
        {
            "question": "In Java, when would you choose a `ConcurrentHashMap` instead of a regular `HashMap`, and what breaks if two objects are `.equals()` to each other but return different `hashCode()` values?",
            "difficulty": "Skill-Adaptive (Java)",
            "focus_guide": "Cover thread safety for concurrent reads/writes and why hash buckets fail lookups if `hashCode` and `equals` disagree.",
            "expected_concepts": ["bucket", "hashcode", "equals", "collision", "thread-safe", "order", "o(1)"],
        },
    ],
}


_REMEDIATION_BANK: Dict[str, Dict[str, Any]] = {
    "cross-validation": {
        "question": "Knowledge Check (from past feedback): Why is a single 80/20 train-test split risky on small or noisy datasets, and how does k-fold cross-validation give a more trustworthy score?",
        "difficulty": "Targeted Remediation",
        "focus_guide": "Explain averaging across k folds to reduce lucky/unlucky splits and detect high variance.",
        "expected_concepts": ["cross-validation", "folds", "variance", "train", "validation", "average"],
    },
    "monitoring": {
        "question": "Knowledge Check (from past feedback): After deploying an API or ML model, what specific runtime and quality metrics would you monitor so you catch silent failures before users complain?",
        "difficulty": "Targeted Remediation",
        "focus_guide": "Mention latency, error rates, structured logs, and input/prediction drift alerts.",
        "expected_concepts": ["latency", "logs", "error", "alert", "drift", "monitoring"],
    },
    "testing": {
        "question": "Knowledge Check (from past feedback): What is the difference between a unit test and an integration test, and how do you test code that calls an external API or database?",
        "difficulty": "Targeted Remediation",
        "focus_guide": "Explain isolated function tests (with mocks) vs. end-to-end component interaction tests.",
        "expected_concepts": ["unit test", "integration", "mock", "edge case", "regression", "assert"],
    },
    "regularization": {
        "question": "Knowledge Check (from past feedback): How does regularization stop a model from memorizing noise in the training set?",
        "difficulty": "Targeted Remediation",
        "focus_guide": "Explain penalizing overly large weights or deep trees so the model stays simpler and generalizes.",
        "expected_concepts": ["penalty", "weights", "overfitting", "generalization", "complexity"],
    },
    "hallucination": {
        "question": "Knowledge Check (from past feedback): Why do LLMs sometimes invent plausible-sounding false facts, and what practical guardrails reduce hallucinations in an app?",
        "difficulty": "Targeted Remediation",
        "focus_guide": "Mention grounding in retrieved context (RAG), citations, temperature tuning, and automated faithfulness checks.",
        "expected_concepts": ["rag", "context", "citation", "grounding", "evaluation", "verification"],
    },
}


def _parse_project_line(raw_line: str) -> Dict[str, str]:
    cleaned = re.sub(r"^[\-\*•\u2022\s]+", "", raw_line).strip()
    cleaned = re.sub(r"\s*\((?:19|20)\d{2}[^)]*\)\s*$", "", cleaned).strip()

    tech = ""
    if "|" in cleaned:
        parts = [p.strip() for p in cleaned.split("|") if p.strip()]
        if len(parts) >= 2:
            title = parts[0]
            tech = ", ".join(parts[1:])
        else:
            title = cleaned
    else:
        title = cleaned

    return {"title": title[:110], "tech": tech[:90]}


def _build_resume_project_question(raw_project: str, role_title: str, angle_idx: int = 0) -> Dict[str, Any]:
    parsed = _parse_project_line(raw_project)
    title = parsed["title"]
    tech = parsed["tech"] or "your chosen stack"
    angle = angle_idx % 4

    if angle == 0:
        q_text = (
            f"Let's discuss your project \"{title}\".\n"
            f"1. What problem does it solve, and how does data flow through {tech} from input to output?\n"
            f"2. Why did you choose {tech} over alternatives, and what trade-off did that create?"
        )
        guide = "Answer in 2 clear parts: (1) problem & end-to-end flow, (2) why you picked those tools and one trade-off."
        concepts = ["problem", "architecture", "trade-off", "data", "workflow", "alternative"]
    elif angle == 1:
        q_text = (
            f"Thinking about reliability in your project \"{title}\" ({tech}):\n"
            f"1. What was the trickiest bug or edge case you ran into while building it?\n"
            f"2. If bad or unexpected user input arrived in production, how would your code handle it safely?"
        )
        guide = "Describe a real bug or failure mode, how you debugged it, and what validation/error handling protects the system."
        concepts = ["bug", "edge case", "validation", "error", "testing", "debug", "logging"]
    elif angle == 2:
        q_text = (
            f"Suppose your project \"{title}\" ({tech}) suddenly receives 10x more users tomorrow:\n"
            f"1. Which component (database, API, model inference, or UI) would slow down first?\n"
            f"2. What concrete change would you make to scale it for a {role_title} team?"
        )
        guide = "Identify the #1 bottleneck, explain why it slows down, and propose one concrete fix (e.g., caching, indexing, async)."
        concepts = ["bottleneck", "latency", "scalability", "caching", "monitoring", "optimize"]
    else:
        q_text = (
            f"How do you prove that your project \"{title}\" ({tech}) actually works accurately?\n"
            f"1. What tests, metrics, or benchmarks did you use to evaluate its quality?\n"
            f"2. What is one limitation it still has, and how would you fix it next?"
        )
        guide = "Share how you tested/measured quality, one honest limitation, and your next improvement."
        concepts = ["testing", "metric", "evaluation", "accuracy", "limitation", "improvement"]

    return {
        "question": q_text,
        "difficulty": "Resume Project Deep-Dive",
        "focus_guide": guide,
        "expected_concepts": concepts,
    }


def _maybe_refine_with_openai(question_obj: Dict[str, Any], role_title: str) -> Dict[str, Any]:
    """Optionally refine a question using an internal configured LLM provider (Gemini/Groq/OpenAI/Ollama)."""
    if not has_configured_llm():
        return question_obj
    prompt = (
        f"Rewrite or refine this technical interview prompt for a student applying as {role_title} "
        f"so it is crystal clear, natural, realistic, and easy to understand while keeping its technical depth.\n"
        f"Original prompt: {question_obj['question']}\n"
        f"Return JSON with keys: question (string), focus_guide (1-sentence string)."
    )
    parsed, _ = call_configured_llm_json(prompt, timeout=8, temperature=0.4)
    if parsed and parsed.get("question"):
        return {
            **question_obj,
            "question": parsed["question"],
            "focus_guide": parsed.get("focus_guide", question_obj.get("focus_guide", "")),
        }
    return question_obj


_ANGLE_THEMES = [
    "debugging a subtle edge case or production failure",
    "system architecture, API contracts, and data modeling",
    "time/space performance, caching, and scalability bottlenecks",
    "automated testing, evaluation metrics, and reliability",
    "security, input validation, and concurrency safety",
    "algorithmic trade-offs and real-world engineering decisions",
]


def _generate_llm_interview_questions(
    role: Dict[str, Any],
    interview_type: str,
    resume_projects: List[str],
    student_skills: List[str],
    claimed_skills: List[str],
    past_missed_concepts: List[str],
    excluded: set[str],
    count: int = 5,
) -> List[Dict[str, Any]]:
    """Generate fresh, understandable, non-repeating Easy->Medium->Hard interview questions via configured LLM."""
    if not has_configured_llm():
        return []

    recent_list = list(excluded)[-24:]
    shuffled_skills = list(student_skills or [])
    random.shuffle(shuffled_skills)
    picked_angles = random.sample(_ANGLE_THEMES, min(3, len(_ANGLE_THEMES)))
    session_seed = random.randint(10000, 99999)

    prompt = (
        f"Session #{session_seed}: You are an experienced, supportive technical interviewer conducting a fresh {interview_type} exam/interview "
        f"for a CS student targeting '{role['title']}' ({role.get('domain', 'Tech')}).\n"
        f"Student skills (prioritized subset): {', '.join(shuffled_skills[:10]) or 'Core CS fundamentals'}\n"
        f"Unverified/claimed skills to probe: {', '.join((claimed_skills or [])[:6]) or 'None'}\n"
        f"Previously missed concepts to reinforce: {', '.join(list(dict.fromkeys(past_missed_concepts or []))[:5]) or 'None'}\n"
        f"Resume projects: {'; '.join([p[:140] for p in (resume_projects or [])[:3]]) or 'General CS coursework/projects'}\n"
        f"Focus themes for THIS exam session: {'; '.join(picked_angles)}.\n"
        f"STRICT UNIQUENESS REQUIREMENT — DO NOT repeat or paraphrase ANY of these already-asked questions:\n"
        + ("\n".join(f"- {p[:160]}" for p in recent_list) if recent_list else "- None")
        + "\n\n"
        f"Generate exactly {count} completely NEW, crystal-clear, easy-to-understand questions progressing across Easy, Medium, and Hard difficulty.\n"
        "Each question should be 1-2 natural spoken sentences a college CS student can immediately understand.\n"
        "Return strict JSON: {\"questions\": [{\"question\": \"...\", \"difficulty\": \"Easy|Medium|Hard|Skill-Adaptive (SkillName)\", "
        "\"focus_guide\": \"1-sentence tip on what a good answer covers\", "
        "\"expected_concepts\": [\"concept1\", \"concept2\", \"concept3\", \"concept4\"]}]}"
    )
    parsed, provider_label = call_configured_llm_json(prompt, timeout=16, temperature=0.85)
    raw_items = (parsed or {}).get("questions") if isinstance(parsed, dict) else None
    if not isinstance(raw_items, list):
        return []

    valid: List[Dict[str, Any]] = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        q_text = str(item.get("question", "")).strip()
        if len(q_text) < 15 or q_text in excluded:
            continue
        concepts = [str(c).strip() for c in (item.get("expected_concepts") or []) if str(c).strip()]
        valid.append(
            {
                "question": q_text,
                "difficulty": str(item.get("difficulty") or f"AI-Adaptive ({provider_label})"),
                "focus_guide": str(item.get("focus_guide") or "Explain core reasoning, a concrete example, and key trade-offs."),
                "expected_concepts": concepts[:6] or ["design", "trade-off", "example", "testing"],
            }
        )
    return valid


def get_questions_for_role(
    role: Dict[str, Any],
    resume_projects: List[str] | None = None,
    interview_type: str = "Technical",
    student_skills: List[str] | None = None,
    claimed_skills: List[str] | None = None,
    past_missed_concepts: List[str] | None = None,
    exclude_prompts: List[str] | None = None,
    rotate_offset: int = 0,
) -> List[Dict[str, Any]]:
    """
    Build an evidence-aware, non-repeating question sequence:
    1. Excludes questions already asked in recent sessions (`exclude_prompts`)
    2. Injects a targeted remediation question if the student missed key concepts earlier
    3. Rotates across resume projects & 4 engineering angles (Architecture, Reliability, Scale, Evaluation)
    4. Prioritizes Claimed (unverified) skills over already-Demonstrated skills
    """
    excluded = {p.strip() for p in (exclude_prompts or []) if p.strip()}

    # Use internal LLM first when configured so students get truly fresh, context-aware questions every attempt
    llm_questions = _generate_llm_interview_questions(
        role=role,
        interview_type=interview_type,
        resume_projects=resume_projects or [],
        student_skills=student_skills or [],
        claimed_skills=claimed_skills or [],
        past_missed_concepts=past_missed_concepts or [],
        excluded=excluded,
        count=5,
    )
    if len(llm_questions) >= 3:
        return llm_questions[:6]

    if interview_type in ("HR", "Behavioral"):
        pool = list(GENERAL_INTERVIEW_BANK.get(interview_type, GENERAL_INTERVIEW_BANK["Behavioral"]))
        fresh = [q for q in pool if q["question"].strip() not in excluded]
        reused = [q for q in pool if q["question"].strip() in excluded]
        ordered = llm_questions + fresh + reused
        if rotate_offset and len(ordered) > 1:
            shift = rotate_offset % len(ordered)
            ordered = ordered[shift:] + ordered[:shift]
        return ordered

    questions: List[Dict[str, Any]] = []
    seen_prompts: set[str] = set()

    def _add(q: Dict[str, Any]) -> None:
        prompt = q["question"].strip()
        if prompt not in seen_prompts:
            seen_prompts.add(prompt)
            questions.append(q)

    # 1. Targeted remediation on concepts missed in past interviews (helps student actually improve!)
    for mc in (past_missed_concepts or []):
        rem_q = _REMEDIATION_BANK.get(mc.lower())
        if rem_q and rem_q["question"].strip() not in excluded:
            _add(rem_q)
            break

    # 2. Resume project deep-dives across projects & angles
    valid_projects = [p.strip() for p in (resume_projects or []) if len(p.strip()) > 15]
    if valid_projects:
        for angle_try in range(4):
            proj_idx = (rotate_offset + angle_try) % len(valid_projects)
            angle_idx = (rotate_offset + angle_try) % 4
            proj_q = _build_resume_project_question(valid_projects[proj_idx], role["title"], angle_idx=angle_idx)
            if proj_q["question"].strip() not in excluded:
                _add(_maybe_refine_with_openai(proj_q, role["title"]))
                break
        else:
            proj_q = _build_resume_project_question(valid_projects[0], role["title"], angle_idx=rotate_offset % 4)
            _add(proj_q)

    # 3. Prioritize Claimed (unverified) skills first, then remaining student skills
    claimed_set = set(claimed_skills or [])
    prioritized_skills = sorted(
        list(student_skills or []),
        key=lambda s: (0 if s in claimed_set else 1, s),
    )
    for sk in prioritized_skills:
        variants = SKILL_QUESTION_BANK.get(sk, [])
        if not variants:
            continue
        # Pick first unseen variant for this skill
        picked = next((v for v in variants if v["question"].strip() not in excluded), variants[rotate_offset % len(variants)])
        _add(picked)

    # 4. Role-specific core questions
    for q in role.get("interview_questions", []):
        _add(q)

    fresh = [q for q in questions if q["question"].strip() not in excluded]
    reused = [q for q in questions if q["question"].strip() in excluded]

    if rotate_offset and len(fresh) > 1:
        # Keep remediation/project first on some turns, rotate skill/role questions
        shift = rotate_offset % len(fresh)
        fresh = fresh[shift:] + fresh[:shift]

    ordered = llm_questions + fresh + reused
    if interview_type == "Resume-Based":
        return ordered[:4]
    return ordered[:6]


def _normalize_for_concept_match(text: str) -> str:
    lowered = text.lower()
    lowered = re.sub(r"[-_/]+", " ", lowered)
    return re.sub(r"\s+", " ", lowered).strip()


_CONCEPT_SYNONYMS: Dict[str, List[str]] = {
    "cross-validation": ["k-fold", "kfold", "cross validation", "cv", "folds"],
    "overfitting": ["overfit", "memorize", "memorizing", "high variance"],
    "underfitting": ["underfit", "too simple", "high bias"],
    "regularization": ["l1", "l2", "lasso", "ridge", "penalty", "weight decay", "dropout"],
    "scalability": ["scale", "scaling", "10x", "100x", "horizontal", "throughput"],
    "latency": ["slow", "response time", "delay", "ms", "fast", "speed"],
    "caching": ["cache", "redis", "memoize", "memoization"],
    "monitoring": ["monitor", "alert", "metrics", "observability", "telemetry", "prometheus"],
    "testing": ["unit test", "integration test", "pytest", "jest", "assert", "test suite"],
    "validation": ["validate", "pydantic", "schema", "sanitize", "input check"],
    "trade-off": ["tradeoff", "downside", "pros and cons", "cost", "compromise"],
    "hallucination": ["hallucinate", "made up", "fabricate", "ungrounded", "false fact"],
    "idempotent": ["idempotency", "duplicate", "retry safe", "upsert"],
    "leakage": ["leak", "leaking", "test contamination"],
}


_SBERT_MODEL = None
_SBERT_CHECKED = False


def _semantic_similarity(ref_text: str, answer_text: str) -> tuple[float, str]:
    """
    Compute semantic similarity using Sentence-BERT if installed, otherwise
    enhanced unigram+bigram TF-IDF cosine similarity.
    """
    global _SBERT_MODEL, _SBERT_CHECKED
    if not _SBERT_CHECKED:
        _SBERT_CHECKED = True
        try:
            from sentence_transformers import SentenceTransformer

            _SBERT_MODEL = SentenceTransformer("all-MiniLM-L6-v2")
        except Exception:
            _SBERT_MODEL = None

    if _SBERT_MODEL is not None:
        try:
            emb = _SBERT_MODEL.encode([ref_text, answer_text], normalize_embeddings=True)
            sim = float((emb[0] * emb[1]).sum())
            return max(0.0, sim), "Semantic SBERT + Rubric"
        except Exception:
            pass

    try:
        vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        mat = vec.fit_transform([ref_text, answer_text])
        sim = float(cosine_similarity(mat[0:1], mat[1:2])[0][0])
    except ValueError:
        sim = 0.0
    return sim, "Local Semantic Synonym + TF-IDF Rubric"


def _concept_present(concept: str, norm_answer: str) -> bool:
    norm_c = _normalize_for_concept_match(concept)
    if norm_c in norm_answer:
        return True
    for syn in _CONCEPT_SYNONYMS.get(concept.lower(), []):
        if _normalize_for_concept_match(syn) in norm_answer:
            return True
    return False


def _evaluate_locally(
    question_obj: Dict[str, Any],
    answer: str,
    role_title: str,
) -> Dict[str, Any]:
    cleaned = answer.strip()
    words = re.findall(r"\b\w+\b", cleaned.lower())
    word_count = len(words)
    sentences = [s.strip() for s in re.split(r"[.!?]+", cleaned) if s.strip()]

    expected = question_obj.get("expected_concepts", [])
    norm_answer = _normalize_for_concept_match(cleaned)

    covered = [c for c in expected if _concept_present(c, norm_answer)]
    missed = [c for c in expected if not _concept_present(c, norm_answer)]
    concept_ratio = (len(covered) / len(expected)) if expected else 0.5

    ref_text = question_obj["question"] + " " + " ".join(expected) + " " + role_title
    sim, sim_label = _semantic_similarity(ref_text, cleaned)

    technical_accuracy = round(min(100.0, (0.75 * concept_ratio + 0.25 * min(1.0, sim * 2.0)) * 100.0), 1)
    semantic_relevance = round(min(100.0, (0.55 * concept_ratio + 0.45 * min(1.0, sim * 2.4)) * 100.0), 1)

    reasoning_markers = ["because", "therefore", "trade-off", "tradeoff", "however", "whereas", "for example", "step", "complexity", "so that"]
    reasoning_hits = sum(1 for m in reasoning_markers if m in cleaned.lower())
    depth_bonus = min(1.0, reasoning_hits / 2.5)
    length_factor = min(1.0, word_count / 70.0)
    conceptual_understanding = round(
        min(100.0, (0.50 * concept_ratio + 0.30 * length_factor + 0.20 * depth_bonus) * 100.0),
        1,
    )

    if word_count == 0:
        communication = 0.0
    else:
        unique_ratio = len(set(words)) / word_count
        avg_sent_len = word_count / max(1, len(sentences))
        sent_score = 1.0 if 8 <= avg_sent_len <= 32 else 0.65
        length_ok = 1.0 if word_count >= 25 else (word_count / 25.0)
        communication = round(
            min(100.0, (0.45 * length_ok + 0.30 * sent_score + 0.25 * min(1.0, unique_ratio * 1.4)) * 100.0),
            1,
        )

    ps_markers = ["edge case", "diagnose", "measure", "compare", "alternative", "optimize", "validate", "test", "if ", "monitor"]
    ps_hits = sum(1 for m in ps_markers if m in cleaned.lower())
    problem_solving = round(
        min(100.0, (0.45 * concept_ratio + 0.35 * min(1.0, ps_hits / 2.5) + 0.20 * length_factor) * 100.0),
        1,
    )

    evidence_confidence = round(min(95.0, (0.60 * min(1.0, word_count / 60.0) + 0.40 * (1.0 if expected else 0.5)) * 100.0), 1)

    overall = round(
        (0.26 * technical_accuracy)
        + (0.22 * semantic_relevance)
        + (0.20 * conceptual_understanding)
        + (0.16 * communication)
        + (0.16 * problem_solving),
        1,
    )

    feedback: List[str] = []
    if word_count < 25:
        feedback.append("Your answer is quite short. Aim for 3–5 clear sentences explaining what, why, and one concrete example.")
    if covered:
        feedback.append(f"Good coverage of key ideas: {', '.join(covered)}.")
    if missed:
        feedback.append(f"You can strengthen this answer by also mentioning: {', '.join(missed[:4])}.")
    if reasoning_hits == 0:
        feedback.append("Try explaining *why* ('because', 'for example', 'trade-off') rather than just naming terms.")
    if not feedback:
        feedback.append("Clear, well-structured response covering the core concepts.")

    return {
        "mode": sim_label,
        "overall_score": overall,
        "relevance_score": semantic_relevance,
        "completeness_score": conceptual_understanding,
        "clarity_score": communication,
        "metrics": {
            "technical_accuracy": technical_accuracy,
            "semantic_relevance": semantic_relevance,
            "conceptual_understanding": conceptual_understanding,
            "communication": communication,
            "problem_solving": problem_solving,
            "assessment_confidence": evidence_confidence,
        },
        "covered_concepts": covered,
        "missed_concepts": missed,
        "word_count": word_count,
        "feedback": feedback,
    }


def _evaluate_with_openai(
    question_obj: Dict[str, Any],
    answer: str,
    role_title: str,
    api_key: str,
) -> Dict[str, Any]:
    prompt = (
        f"You are a supportive senior technical interviewer evaluating a student for {role_title}.\n"
        f"Question: {question_obj['question']}\n"
        f"Expected concepts: {', '.join(question_obj.get('expected_concepts', []))}\n"
        f"Candidate answer: {answer}\n\n"
        "Respond strictly as JSON with keys: overall_score (0-100), relevance_score (0-100), "
        "completeness_score (0-100), clarity_score (0-100), metrics (object with technical_accuracy, "
        "semantic_relevance, conceptual_understanding, communication, problem_solving, assessment_confidence), "
        "covered_concepts (list), missed_concepts (list), feedback (list of 2-4 concise, encouraging strings)."
    )
    body = json.dumps(
        {
            "model": os.getenv("CAREERVISION_LLM_MODEL", "gpt-4o-mini"),
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    parsed = json.loads(raw["choices"][0]["message"]["content"])
    parsed["mode"] = "LLM Evaluator (OpenAI API)"
    parsed["word_count"] = len(re.findall(r"\b\w+\b", answer))
    return parsed


def evaluate_interview_answer(
    question_obj: Dict[str, Any],
    answer: str,
    role_title: str,
    use_llm_if_available: bool = True,
) -> Dict[str, Any]:
    if not answer or not answer.strip():
        return {
            "mode": "Local Rubric Evaluator (Offline)",
            "overall_score": 0.0,
            "relevance_score": 0.0,
            "completeness_score": 0.0,
            "clarity_score": 0.0,
            "metrics": {
                "technical_accuracy": 0.0,
                "semantic_relevance": 0.0,
                "conceptual_understanding": 0.0,
                "communication": 0.0,
                "problem_solving": 0.0,
                "assessment_confidence": 0.0,
            },
            "covered_concepts": [],
            "missed_concepts": question_obj.get("expected_concepts", []),
            "word_count": 0,
            "feedback": ["Please enter an answer before submitting."],
        }

    if use_llm_if_available and has_configured_llm():
        prompt = (
            f"You are a supportive senior technical interviewer evaluating a student for {role_title}.\n"
            f"Question: {question_obj['question']}\n"
            f"Expected concepts: {', '.join(question_obj.get('expected_concepts', []))}\n"
            f"Candidate answer: {answer}\n\n"
            "Respond strictly as JSON with keys: overall_score (0-100), relevance_score (0-100), "
            "completeness_score (0-100), clarity_score (0-100), metrics (object with technical_accuracy, "
            "semantic_relevance, conceptual_understanding, communication, problem_solving, assessment_confidence), "
            "covered_concepts (list), missed_concepts (list), feedback (list of 2-4 concise, encouraging strings)."
        )
        parsed, provider_label = call_configured_llm_json(prompt, timeout=18, temperature=0.2)
        if parsed and "overall_score" in parsed:
            parsed["mode"] = provider_label
            parsed["word_count"] = len(re.findall(r"\b\w+\b", answer))
            return parsed

    return _evaluate_locally(question_obj, answer, role_title)


_FOLLOWUP_TEMPLATES: Dict[str, str] = {
    "cross-validation": "Follow-up: You didn't mention cross-validation yet — how would you use k-fold cross-validation here to make sure your result isn't just lucky on one train/test split?",
    "regularization": "Follow-up: How would adding regularization (like L1/L2 or depth limits) help control model complexity in the situation you just described?",
    "monitoring": "Follow-up: Once your solution is live for real users, what specific metric or error log would you monitor so you catch silent failures early?",
    "testing": "Follow-up: What kind of automated unit or integration tests would you write to make sure future code edits don't break this behavior?",
    "latency": "Follow-up: If response time becomes too slow under heavy user load, how would you measure where the delay comes from and speed it up?",
    "trade-off": "Follow-up: Every engineering choice has a downside — what is the biggest trade-off or cost of the approach you just described?",
    "scalability": "Follow-up: If 100x more users or data arrived tomorrow, which part of your design would slow down or break first, and how would you fix it?",
    "hallucination": "Follow-up: How would you test whether the AI output is grounded in real retrieved facts rather than sounding confident while making something up?",
}


def build_adaptive_followup(
    prev_question: Dict[str, Any],
    prev_eval: Dict[str, Any],
    role_title: str,
    prev_answer: str = "",
) -> Dict[str, Any]:
    missed = prev_eval.get("missed_concepts", [])
    score = prev_eval.get("overall_score", 0.0)

    if has_configured_llm():
        goal = (
            f"probe the missed idea(s) {', '.join(missed[:3])}"
            if (missed and score < 78)
            else "challenge the student on a practical scaling or trade-off scenario"
        )
        prompt = (
            f"You are a supportive technical interviewer interviewing a student for {role_title}.\n"
            f"Previous question: {prev_question.get('question', '')}\n"
            f"Candidate answer: {prev_answer[:700] or '(short answer)'}\n"
            f"Score: {score}/100. Goal: {goal}.\n"
            "Write ONE crystal-clear conversational follow-up question (1-2 sentences) directly referencing what the candidate said.\n"
            "Return strict JSON: {\"question\": \"...\", \"focus_guide\": \"...\", \"expected_concepts\": [\"c1\", \"c2\", \"c3\"]}"
        )
        parsed, _ = call_configured_llm_json(prompt, timeout=10, temperature=0.55)
        if parsed and str(parsed.get("question", "")).strip():
            concepts = [str(c).strip() for c in (parsed.get("expected_concepts") or []) if str(c).strip()]
            return {
                "question": str(parsed["question"]).strip(),
                "difficulty": "Adaptive Stretch" if score >= 78 else "Adaptive Follow-up",
                "focus_guide": str(parsed.get("focus_guide") or "Build directly on your previous answer with a concrete example."),
                "expected_concepts": concepts[:5] or (missed[:4] + ["trade-off", "example"]),
            }

    if missed and score < 78:
        for m in missed:
            if m.lower() in _FOLLOWUP_TEMPLATES:
                return {
                    "question": _FOLLOWUP_TEMPLATES[m.lower()],
                    "difficulty": "Adaptive Follow-up",
                    "focus_guide": f"Give a concrete, practical explanation of how {m} fits into your previous answer.",
                    "expected_concepts": missed[:4] + ["example", "trade-off"],
                }

        focus_concept = missed[0]
        return {
            "question": (
                f"Follow-up: In your previous answer, you didn't mention '{focus_concept}'. "
                f"In simple terms, why does {focus_concept} matter here, and how would you apply it?"
            ),
            "difficulty": "Adaptive Follow-up",
            "focus_guide": f"Explain what {focus_concept} does in this context and give one short example.",
            "expected_concepts": missed[:4] + ["trade-off", "example"],
        }

    return {
        "question": (
            f"Follow-up (Real-World Scaling): Your explanation covered the fundamentals well. "
            f"Now suppose 100x more users or data hit this system tomorrow — what single bottleneck breaks first, and how would you redesign or monitor it?"
        ),
        "difficulty": "Adaptive Stretch",
        "focus_guide": "Pick one concrete bottleneck (e.g., database queries, memory, API latency) and explain your fix + monitoring plan.",
        "expected_concepts": ["bottleneck", "latency", "monitoring", "scaling", "trade-off", "testing"],
    }


def build_adaptive_next_question(
    prev_question: Dict[str, Any],
    prev_eval: Dict[str, Any],
    role_title: str,
    prev_answer: str = "",
    student_skills: List[str] | None = None,
    claimed_skills: List[str] | None = None,
    asked_prompts: List[str] | None = None,
    fallback_question: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Real-time adaptive question engine used during both Proctored Exams (Assessment)
    and Live Adaptive interviews:
    - Score >= 78 -> step UP difficulty (Hard / scale / edge-case / architecture challenge)
    - 45 <= Score < 78 -> Medium follow-up or unverified skill probe
    - Score < 45 -> step DOWN to Easy foundational remediation on missed concepts
    """
    score = float(prev_eval.get("overall_score", 0.0) or 0.0)
    missed = prev_eval.get("missed_concepts", [])
    excluded = {p.strip() for p in (asked_prompts or []) if p and p.strip()}

    if score >= 78:
        next_tier = "Hard"
        directive = (
            "The student answered strongly. Step UP to a Hard, realistic scenario testing scale, failure recovery, "
            "memory/latency trade-offs, or subtle edge cases on their next target skill."
        )
    elif score >= 45:
        next_tier = "Medium"
        directive = (
            f"The student missed {', '.join(missed[:3]) or 'some details'}. Probe deeper at Medium difficulty "
            "by connecting what they said to an unverified skill or practical debugging scenario."
        )
    else:
        next_tier = "Easy"
        directive = (
            f"The student struggled ({score}/100). Step DOWN to an encouraging, crystal-clear Easy foundational question "
            f"that helps them demonstrate core understanding of {', '.join(missed[:2]) or 'the fundamentals'}."
        )

    if has_configured_llm():
        seed_num = random.randint(1000, 9999)
        target_skills = list(dict.fromkeys((claimed_skills or []) + (student_skills or [])))
        random.shuffle(target_skills)
        prompt = (
            f"Adaptive Exam Turn (Seed #{seed_num}) for {role_title}.\n"
            f"Previous Question: {prev_question.get('question', '')}\n"
            f"Student Answer: {prev_answer[:700] or '(brief)'}\n"
            f"Previous Score: {score}/100. Target Difficulty: {next_tier}.\n"
            f"Adaptation Directive: {directive}\n"
            f"Candidate Skills: {', '.join(target_skills[:8]) or 'Core CS'}\n"
            f"NEVER repeat or paraphrase any of these already-asked prompts:\n"
            + ("\n".join(f"- {p[:150]}" for p in list(excluded)[-15:]) if excluded else "- None")
            + "\n\n"
            "Generate ONE brand-new, natural, crystal-clear question (1-2 sentences).\n"
            'Return strict JSON: {"question": "...", "difficulty": "'
            + next_tier
            + '", "focus_guide": "1-sentence tip", "expected_concepts": ["c1", "c2", "c3", "c4"]}'
        )
        parsed, provider = call_configured_llm_json(prompt, timeout=12, temperature=0.8)
        q_txt = str((parsed or {}).get("question", "")).strip()
        if len(q_txt) >= 15 and q_txt not in excluded:
            concepts = [str(c).strip() for c in (parsed.get("expected_concepts") or []) if str(c).strip()]
            return {
                "question": q_txt,
                "difficulty": f"Adaptive {next_tier} ({provider})",
                "focus_guide": str(parsed.get("focus_guide") or "State the core principle, concrete example, and trade-off."),
                "expected_concepts": concepts[:6] or (missed[:4] + ["trade-off", "example"]),
            }

    if fallback_question and fallback_question.get("question", "").strip() not in excluded:
        return {**fallback_question, "difficulty": f"Adaptive {next_tier} ({fallback_question.get('difficulty', 'Core')})"}
    return build_adaptive_followup(prev_question, prev_eval, role_title, prev_answer=prev_answer)


def summarize_interview_session(transcript: List[Dict[str, Any]]) -> Dict[str, Any]:
    evals = [t["evaluation"] for t in transcript if t.get("sender") == "candidate" and t.get("evaluation")]
    if not evals:
        return {"overall_score": 0.0, "metrics": {}, "turns_evaluated": 0, "summary_notes": ["No candidate answers submitted."]}

    metric_keys = [
        "technical_accuracy",
        "semantic_relevance",
        "conceptual_understanding",
        "communication",
        "problem_solving",
        "assessment_confidence",
    ]
    avg_metrics: Dict[str, float] = {}
    for k in metric_keys:
        vals = [e.get("metrics", {}).get(k, e.get("overall_score", 0.0)) for e in evals]
        avg_metrics[k] = round(sum(vals) / len(vals), 1)

    overall = round(sum(e.get("overall_score", 0.0) for e in evals) / len(evals), 1)
    strongest = max(
        ((k, v) for k, v in avg_metrics.items() if k != "assessment_confidence"),
        key=lambda kv: kv[1],
    )
    weakest = min(
        ((k, v) for k, v in avg_metrics.items() if k != "assessment_confidence"),
        key=lambda kv: kv[1],
    )

    notes = [
        f"Strongest dimension: {strongest[0].replace('_', ' ').title()} ({strongest[1]}/100).",
        f"Primary area to improve: {weakest[0].replace('_', ' ').title()} ({weakest[1]}/100).",
    ]
    return {
        "overall_score": overall,
        "metrics": avg_metrics,
        "turns_evaluated": len(evals),
        "summary_notes": notes,
    }
