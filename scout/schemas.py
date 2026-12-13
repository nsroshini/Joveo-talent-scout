"""Pydantic models.

Two kinds:
* LLM output schemas (ClarityCheck, SearchPlan, BatchAnalysis, BriefDraft) - passed to
  `with_structured_output`, so the model can only return these shapes.
* The final MarketBrief - assembled in code from the LLM draft plus numbers computed in
  Python, then validated. Numbers never come from free text.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Confidence = Literal["High", "Medium", "Low"]
EmployerType = Literal["product", "service", "other"]
OutlookLabel = Literal["Favourable", "Competitive", "Hard to fill"]


# --------------------------------------------------------------------------- LLM schemas
class NormalizedRequest(BaseModel):
    role: str = Field(description="Specific job title to research, e.g. 'Software Engineer' not 'Engineer'.")
    location: str = Field(description="City or region as free text for the jobs API, e.g. 'Austin' or 'Texas'. Empty string means the whole country.")
    country_code: str = Field(description="Two-letter lowercase country code supported by Adzuna, e.g. 'us', 'in', 'gb'.")
    seniority: Optional[str] = Field(default=None, description="e.g. 'junior', 'mid', 'senior'; null if not specified.")
    work_mode: Literal["onsite", "remote", "hybrid", "any"] = "any"


class ClarityCheck(BaseModel):
    is_clear: bool = Field(description="True only if role AND location are specific enough to search.")
    reasoning: str = Field(description="One sentence on why the request is or is not clear.")
    questions: list[str] = Field(default_factory=list, description="1-3 targeted questions if not clear; empty if clear.")
    normalized: NormalizedRequest
    assumptions: list[str] = Field(default_factory=list, description="Anything you had to assume to fill 'normalized'.")


class SearchPlan(BaseModel):
    title_variants: list[str] = Field(description="2-4 job titles employers actually use for this role.")
    where: str = Field(description="Location text for the jobs API; empty string for whole country.")
    country_code: str
    max_days_old: int = Field(description="Only postings newer than this many days.")
    target_postings: int = Field(description="How many relevant postings we aim to analyse.")
    rationale: str = Field(description="One or two sentences explaining the plan.")


class PostingAnalysis(BaseModel):
    posting_id: str
    relevant: bool = Field(description="False if the posting is clearly a different job from the target role.")
    skills: list[str] = Field(description="Concrete skills/tools/certifications required, canonical names, each once.")
    employer_type: EmployerType = Field(
        default="other",
        description="product = the employer builds and sells its own products or platforms; service = it sells "
                    "services to other companies (IT services, consulting, outsourcing, staffing/recruitment "
                    "agencies); other = public sector, hospitals, schools, or not clear.")


class BatchAnalysis(BaseModel):
    postings: list[PostingAnalysis]


class InsightDraft(BaseModel):
    fact_id: str = Field(description="The id of the fact this insight is based on.")
    text: str = Field(description="One-sentence insight for a client. Reuse the fact's numbers exactly.")


class BriefDraft(BaseModel):
    summary: str = Field(description="2-3 sentences on the market for this role and location.")
    insights: list[InsightDraft] = Field(description="4-7 insights, each tied to one fact.")
    suggested_job_title: str = Field(description="Pick from the observed titles list.")
    title_rationale: str
    outlook: OutlookLabel
    outlook_reason: str = Field(description="One line, citing the signals.")


# --------------------------------------------------------------------------- final brief
class Insight(BaseModel):
    text: str
    dimension: Literal["demand", "compensation", "skills"]
    confidence: Confidence
    n_postings: int
    fact_id: str


class SalaryBand(BaseModel):
    currency: str
    period: Literal["annual", "monthly"]
    low: float = Field(description="25th percentile")
    median: float
    high: float = Field(description="75th percentile")
    n_postings: int = Field(description="Postings with employer-disclosed pay behind this band")


class Recommendations(BaseModel):
    suggested_job_title: str
    title_rationale: str
    salary_band: Optional[SalaryBand] = None
    salary_note: str = ""
    top_skills: list[str]


class HiringOutlook(BaseModel):
    label: OutlookLabel
    reason: str


class QA(BaseModel):
    question: str
    answer: str


class CountItem(BaseModel):
    name: str
    count: int


class EmployerItem(BaseModel):
    name: str
    count: int = Field(description="Relevant postings from this employer")
    type: EmployerType


class MarketStats(BaseModel):
    n_relevant: int
    n_with_pay: int
    pay_disclosure_share: float
    currency: str = Field(description="Currency the pay figures are shown in")
    source_currency: Optional[str] = Field(default=None, description="Currency the postings state pay in")
    fx_rate: Optional[float] = Field(default=None, description="Units of `currency` per unit of `source_currency`, if converted")
    fx_date: Optional[str] = None
    period: Literal["annual", "monthly"]
    salary_median: Optional[float] = None
    salary_p25: Optional[float] = None
    salary_p75: Optional[float] = None
    salary_median_local: Optional[float] = Field(default=None, description="Median in source_currency, when converted")
    salary_p25_local: Optional[float] = None
    salary_p75_local: Optional[float] = None
    pay_by_seniority: list[dict] = Field(default_factory=list, description="Pay per level read from titles: level, n, median, p25, p75")
    weekly_postings: list[dict] = Field(default_factory=list, description="Relevant postings per week, oldest first: weeks_ago, count")
    posted_last_7_days: int
    posted_last_30_days: int
    newest_posting: Optional[str] = None
    oldest_posting: Optional[str] = None
    unique_employers: int
    top_employers: list[CountItem]
    employers: list[EmployerItem] = Field(default_factory=list, description="Every employer with a relevant posting")
    employer_mix: dict[str, int] = Field(default_factory=dict, description="Relevant postings per employer type")
    top_skills: list[CountItem]
    top_titles: list[CountItem]
    skills_analysed_postings: int = Field(description="Postings whose skills were successfully extracted")


class RunNotes(BaseModel):
    questions_asked: list[QA]
    search_plan: Optional[SearchPlan] = None
    search_queries: list[str]
    retries_used: int
    postings_fetched: int
    postings_after_dedupe: int
    postings_analysed: int
    assumptions: list[str]
    errors: list[str]
    data_source: str = "Adzuna Jobs API"
    generated_at: str


class MarketBrief(BaseModel):
    role: str
    location: str
    summary: str
    insights: list[Insight]
    recommendations: Recommendations
    hiring_outlook: HiringOutlook
    market_stats: MarketStats
    run_notes: RunNotes
