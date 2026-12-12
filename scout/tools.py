"""The jobs API exposed to the model as a LangChain tool.

`response_format="content_and_artifact"`: the model only sees a short text summary (cheap on
tokens), while the full posting list rides along as the ToolMessage artifact for the graph.
"""

from __future__ import annotations

from langchain_core.tools import tool

from . import adzuna, config


@tool(response_format="content_and_artifact")
def search_jobs(
    what: str,
    where: str,
    country: str,
    max_days_old: int = 30,
    pages: int = 2,
    distance_km: int | None = None,
) -> tuple[str, list[dict]]:
    """Search live job postings on Adzuna.

    Args:
        what: Job title keywords, e.g. "data analyst". Use one title variant per call.
        where: City or region, e.g. "Bangalore" or "Texas". Empty string searches the whole country.
        country: Two-letter lowercase country code, e.g. "in", "us", "gb".
        max_days_old: Only return postings newer than this many days (7-90).
        pages: Number of 50-result pages to fetch (1-5). Use more pages for common roles.
        distance_km: Optional search radius around `where`, in km.
    """
    pages = max(1, min(int(pages), config.MAX_PAGES_PER_CALL))
    max_days_old = max(1, min(int(max_days_old), 365))
    label = f"'{what}' in '{where or country.upper()}' ({country}, <= {max_days_old}d"
    label += f", {distance_km}km)" if distance_km else ")"

    postings: list[dict] = []
    total_available = None
    for page in range(1, pages + 1):
        try:
            data = adzuna.search_page(what, where, country, page, max_days_old, distance_km)
        except adzuna.AdzunaError as e:
            if postings:  # keep what we already have from earlier pages
                break
            return f"ERROR searching {label}: {e}", []
        total_available = data.get("count", total_available)
        results = data.get("results", [])
        postings.extend(adzuna.normalise(r, country.lower(), what) for r in results)
        if len(results) < 50:  # no more pages
            break

    summary = (
        f"Search {label}: got {len(postings)} postings "
        f"(Adzuna reports {total_available if total_available is not None else 'unknown'} total matches)."
    )
    return summary, postings
