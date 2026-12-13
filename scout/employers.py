"""Employer names and types: merge name variants, apply known types, remember types across runs.

- `company_key` folds variants of one company together ("Judge Group, Inc." and "Judge Group",
  "Infosys Ltd" and "Infosys Limited") so they count as one employer.
- `KNOWN_TYPES` fixes the type of well-known companies, so the most visible names never depend on
  a model's judgement.
- The memory file keeps the type each company was given in earlier runs. It is used only for
  companies with no analysed posting in this run, so the same company keeps the same label.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

MEMORY_FILE = Path(__file__).resolve().parent.parent / "data" / "employer_types.json"

_SUFFIXES = {
    "inc", "incorporated", "llc", "ltd", "limited", "pvt", "private", "plc", "corp", "corporation",
    "co", "company", "international", "holdings", "gmbh", "ag", "sa", "bv", "nv", "llp", "lp", "pte", "pty", "srl", "spa", "the",
}
_COUNTRIES = {"india", "usa", "us", "uk", "america", "canada", "australia", "singapore", "germany"}


def company_key(name: str) -> str:
    """Lowercase, no punctuation, no legal suffixes, no trailing country ("Accenture India Pvt Ltd" -> "accenture")."""
    words = re.sub(r"[^a-z0-9&+]+", " ", (name or "").lower()).split()
    words = [w for w in words if w not in _SUFFIXES]
    while len(words) > 1 and words[-1] in _COUNTRIES:
        words.pop()
    return " ".join(words)


# Well-known companies whose type is not in doubt. Keys are company_key() values.
_SERVICE = [
    # IT services, outsourcing and consulting
    "tcs", "tata consultancy services", "infosys", "wipro", "hcl technologies", "hcltech", "tech mahindra",
    "accenture", "cognizant", "cognizant technology solutions", "capgemini", "deloitte", "pwc",
    "pricewaterhousecoopers", "ey", "ernst & young", "kpmg", "ibm consulting", "ltimindtree", "mphasis",
    "hexaware technologies", "persistent systems", "zensar technologies", "birlasoft", "coforge", "ntt data",
    "dxc technology", "atos", "genpact", "wns", "epam systems", "globant", "virtusa", "mindtree",
    "l&t technology services", "cgi", "booz allen hamilton", "leidos", "saic", "mckinsey & company",
    "boston consulting group", "bain & company",
    # staffing and recruitment agencies
    "randstad", "adecco", "manpowergroup", "manpower", "teamlease", "teamlease services", "quess corp",
    "robert half", "hays", "kelly services", "kforce", "insight global", "teksystems", "aerotek", "actalent",
    "jobot", "judge group", "apex systems", "collabera", "cybercoders", "allegis group", "michael page",
    "page personnel", "experis", "randstad digital", "dice", "staffmark", "spherion", "express employment professionals",
]
_PRODUCT = [
    "google", "alphabet", "microsoft", "amazon", "amazon web services", "aws", "apple", "meta", "netflix",
    "salesforce", "oracle", "sap", "adobe", "atlassian", "uber", "airbnb", "spotify", "nvidia", "intel",
    "qualcomm", "cisco", "servicenow", "workday", "intuit", "paypal", "stripe", "shopify", "linkedin",
    "flipkart", "swiggy", "zomato", "razorpay", "paytm", "phonepe", "meesho", "zoho", "freshworks",
    "ola", "cred", "byju s", "nykaa", "myntra", "dream11", "zepto", "postman", "browserstack", "inmobi",
    "samsung", "sony", "tesla", "walmart global tech", "visa", "mastercard", "databricks", "snowflake",
]
KNOWN_TYPES = {**{k: "service" for k in _SERVICE}, **{k: "product" for k in _PRODUCT}}


def display_names(names: Counter) -> dict[str, str]:
    """key -> the most common spelling seen for it (ties: shortest, then alphabetical)."""
    best: dict[str, tuple] = {}
    for name, count in names.items():
        key = company_key(name)
        rank = (-count, len(name), name)
        if key and (key not in best or rank < best[key]):
            best[key] = rank
    return {k: v[2] for k, v in best.items()}


def load_memory() -> dict[str, str]:
    try:
        return json.loads(MEMORY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_memory(types: dict[str, str]) -> None:
    """Merge this run's types into the memory file (best effort)."""
    if not types:
        return
    try:
        memory = load_memory()
        memory.update({k: v for k, v in types.items() if v in ("product", "service")})
        MEMORY_FILE.parent.mkdir(exist_ok=True)
        MEMORY_FILE.write_text(json.dumps(memory, indent=1, sort_keys=True), encoding="utf-8")
    except OSError:
        pass
