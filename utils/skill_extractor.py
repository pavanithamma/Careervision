"""
Skill taxonomy, alias normalization, and deterministic + optional semantic skill extraction.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple


# Canonical skills grouped by category.
# Each canonical skill maps to lowercase aliases/patterns matched safely against text.
SKILL_TAXONOMY: Dict[str, Dict[str, List[str]]] = {
    "Programming Languages": {
        "Python": ["python", "python3"],
        "JavaScript": ["javascript", "js", "ecmascript"],
        "TypeScript": ["typescript", "ts"],
        "Java": ["java"],
        "C++": ["c++", "cpp"],
        "C": ["c programming"],
        "SQL": ["sql", "mysql", "sqlite", "t-sql", "pl/sql"],
        "R": ["r programming", "rstudio"],
        "Bash": ["bash", "shell scripting", "shell script"],
        "Go": ["golang"],
    },
    "Data Science & AI/ML": {
        "Machine Learning": ["machine learning", "ml"],
        "Deep Learning": ["deep learning", "neural networks", "cnn", "rnn"],
        "NLP": ["nlp", "natural language processing", "text mining"],
        "Scikit-learn": ["scikit-learn", "sklearn", "scikit learn"],
        "XGBoost": ["xgboost"],
        "PyTorch": ["pytorch", "torch"],
        "TensorFlow": ["tensorflow", "keras"],
        "Pandas": ["pandas"],
        "NumPy": ["numpy"],
        "Statistics": ["statistics", "statistical analysis", "probability", "hypothesis testing"],
        "A/B Testing": ["a/b testing", "ab testing", "experimentation"],
        "Transformers": ["transformers", "bert", "llm", "large language models"],
        "Hugging Face": ["hugging face", "huggingface"],
        "LangChain": ["langchain"],
        "RAG": ["rag", "retrieval-augmented generation", "retrieval augmented generation"],
        "Vector Databases": ["vector database", "vector databases", "faiss", "chromadb", "pinecone"],
        "MLOps": ["mlops", "model deployment", "model monitoring"],
    },
    "Data & Analytics": {
        "Data Visualization": ["data visualization", "visualization", "matplotlib", "seaborn"],
        "Plotly": ["plotly"],
        "Tableau": ["tableau"],
        "Power BI": ["power bi", "powerbi"],
        "Excel": ["excel", "microsoft excel", "pivot tables"],
        "ETL": ["etl", "elt", "data pipeline", "data pipelines"],
        "Data Cleaning": ["data cleaning", "data wrangling", "preprocessing"],
        "Data Modeling": ["data modeling", "star schema", "dimensional modeling"],
        "Apache Spark": ["apache spark", "pyspark", "spark"],
        "Airflow": ["airflow", "apache airflow"],
        "Kafka": ["kafka", "apache kafka"],
    },
    "Web & Backend": {
        "HTML": ["html", "html5"],
        "CSS": ["css", "css3"],
        "Tailwind CSS": ["tailwind", "tailwindcss", "tailwind css"],
        "React": ["react", "reactjs", "react.js"],
        "Next.js": ["next.js", "nextjs"],
        "Node.js": ["node.js", "nodejs"],
        "Django": ["django"],
        "Flask": ["flask"],
        "FastAPI": ["fastapi"],
        "Streamlit": ["streamlit"],
        "REST API": ["rest api", "restful", "rest apis", "api development"],
        "PostgreSQL": ["postgresql", "postgres"],
        "Redis": ["redis"],
        "Figma": ["figma"],
        "Accessibility": ["accessibility", "a11y", "wcag"],
    },
    "Cloud, DevOps & Security": {
        "Git": ["git", "github", "gitlab"],
        "Docker": ["docker", "containerization", "dockerfile"],
        "Kubernetes": ["kubernetes", "k8s"],
        "CI/CD": ["ci/cd", "cicd", "github actions", "jenkins"],
        "AWS": ["aws", "amazon web services", "ec2", "s3", "lambda"],
        "Azure": ["azure", "microsoft azure"],
        "Linux": ["linux", "ubuntu"],
        "Terraform": ["terraform", "infrastructure as code"],
        "Networking": ["networking", "tcp/ip", "dns", "http"],
        "Monitoring": ["monitoring", "prometheus", "grafana", "observability"],
        "Cybersecurity": ["cybersecurity", "information security", "infosec", "vulnerability assessment"],
        "OWASP": ["owasp", "owasp top 10"],
        "SIEM": ["siem", "splunk"],
        "Wireshark": ["wireshark", "packet analysis"],
        "Firewalls": ["firewall", "firewalls"],
        "Cryptography": ["cryptography", "encryption", "tls", "ssl"],
        "Risk Assessment": ["risk assessment", "threat modeling"],
    },
    "CS Fundamentals & Quality": {
        "Data Structures": ["data structures", "dsa"],
        "Algorithms": ["algorithms", "algorithmic"],
        "System Design": ["system design", "distributed systems"],
        "Unit Testing": ["unit testing", "pytest", "jest", "unittest"],
        "Communication": ["stakeholder communication", "presentation", "technical writing"],
    },
}


def get_skill_category_map() -> Dict[str, str]:
    """Return a lookup mapping canonical skill name -> category name."""
    mapping: Dict[str, str] = {}
    for category, skills in SKILL_TAXONOMY.items():
        for canonical in skills:
            mapping[canonical] = category
    return mapping


def get_all_canonical_skills() -> List[str]:
    """Return sorted list of all supported canonical skill names."""
    return sorted(get_skill_category_map().keys())


def _compile_alias_pattern(alias: str) -> re.Pattern[str]:
    """
    Build a regex that matches the alias on token boundaries, safely handling
    symbols like 'C++', 'CI/CD', 'A/B Testing', 'Next.js'.
    """
    escaped = re.escape(alias.lower())
    return re.compile(rf"(?<![a-z0-9_]){escaped}(?![a-z0-9_])", re.IGNORECASE)


_COMPILED_PATTERNS: List[Tuple[str, str, List[re.Pattern[str]]]] = [
    (category, canonical, [_compile_alias_pattern(alias) for alias in aliases])
    for category, skills in SKILL_TAXONOMY.items()
    for canonical, aliases in skills.items()
]


def extract_skills(text: str) -> Dict[str, List[str]]:
    """
    Extract canonical skills from resume or profile text.

    Args:
        text: Cleaned document text.

    Returns:
        Dictionary with:
          - 'skills': sorted list of detected canonical skills
          - 'by_category': mapping of category -> sorted list of detected skills
    """
    if not text or not text.strip():
        return {"skills": [], "by_category": {}}

    detected_by_category: Dict[str, List[str]] = {}
    detected_set: set[str] = set()

    for category, canonical, patterns in _COMPILED_PATTERNS:
        if any(pat.search(text) for pat in patterns):
            detected_set.add(canonical)
            detected_by_category.setdefault(category, []).append(canonical)

    for cat in detected_by_category:
        detected_by_category[cat].sort()

    return {
        "skills": sorted(detected_set),
        "by_category": detected_by_category,
    }


def normalize_skill_list(raw_skills: List[str]) -> List[str]:
    """Normalize a list of user-supplied or parsed skill strings into canonical names."""
    alias_lookup: Dict[str, str] = {}
    for _, skills in SKILL_TAXONOMY.items():
        for canonical, aliases in skills.items():
            alias_lookup[canonical.lower()] = canonical
            for alias in aliases:
                alias_lookup[alias.lower()] = canonical

    normalized: List[str] = []
    seen: set[str] = set()
    for item in raw_skills:
        cleaned = item.strip()
        if not cleaned:
            continue
        canonical = alias_lookup.get(cleaned.lower(), cleaned)
        if canonical not in seen:
            seen.add(canonical)
            normalized.append(canonical)
    return normalized
