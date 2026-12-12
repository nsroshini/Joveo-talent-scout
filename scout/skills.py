"""Skill name canonicalisation so spelling variants are counted as one skill.

The LLM is asked for canonical names already; this map is the deterministic safety net.
"""

from __future__ import annotations

import re

ALIASES = {
    "postgres": "PostgreSQL", "postgresql": "PostgreSQL", "psql": "PostgreSQL",
    "mysql": "MySQL", "ms sql": "SQL Server", "mssql": "SQL Server", "sql server": "SQL Server",
    "t-sql": "SQL Server", "sql": "SQL", "nosql": "NoSQL", "mongodb": "MongoDB", "mongo": "MongoDB",
    "js": "JavaScript", "javascript": "JavaScript", "ts": "TypeScript", "typescript": "TypeScript",
    "node": "Node.js", "nodejs": "Node.js", "node.js": "Node.js",
    "react": "React", "reactjs": "React", "react.js": "React",
    "python": "Python", "python3": "Python", "py": "Python",
    "golang": "Go", "go": "Go", "c#": "C#", "csharp": "C#", "c++": "C++", "cpp": "C++",
    "java": "Java", "r": "R", "scala": "Scala",
    "aws": "AWS", "amazon web services": "AWS", "gcp": "Google Cloud", "google cloud platform": "Google Cloud",
    "google cloud": "Google Cloud", "azure": "Azure", "microsoft azure": "Azure",
    "k8s": "Kubernetes", "kubernetes": "Kubernetes", "docker": "Docker",
    "ci/cd": "CI/CD", "cicd": "CI/CD",
    "excel": "Excel", "ms excel": "Excel", "microsoft excel": "Excel", "advanced excel": "Excel",
    "power bi": "Power BI", "powerbi": "Power BI", "tableau": "Tableau", "looker": "Looker",
    "ml": "Machine Learning", "machine learning": "Machine Learning",
    "ai": "AI", "artificial intelligence": "AI", "nlp": "NLP", "llm": "LLMs", "llms": "LLMs",
    "autocad": "AutoCAD", "solidworks": "SolidWorks", "revit": "Revit",
    "communication": "Communication", "communication skills": "Communication",
    "stakeholder management": "Stakeholder Management",
}


def canonical(skill: str) -> str:
    s = re.sub(r"\s+", " ", (skill or "").strip())
    if not s:
        return ""
    key = s.lower().rstrip(".")
    if key in ALIASES:
        return ALIASES[key]
    # keep the model's casing if it already looks deliberate (e.g. "dbt", "SAP S/4HANA")
    return s if any(c.isupper() for c in s[1:]) or not s.islower() else s.title()


def canonical_set(skills: list[str]) -> set[str]:
    """Counted once per posting: duplicates and variants collapse into one entry."""
    out: dict[str, str] = {}
    for sk in skills or []:
        c = canonical(sk)
        if c and len(c) <= 60:
            out.setdefault(c.lower(), c)
    return set(out.values())
