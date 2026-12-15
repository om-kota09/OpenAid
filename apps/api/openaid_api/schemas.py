from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Category = Literal[
    "legal", "health", "employment", "language_learning", "housing", "food", "benefits", "safety"
]
DeliveryMode = Literal["in_person", "phone", "online"]
FeeStatus = Literal["free", "sliding_scale", "fees_vary", "paid", "unknown"]
ReviewState = Literal["unreviewed", "source_checked", "human_reviewed", "needs_recheck"]
LanguageCode = Annotated[str, Field(pattern=r"^[a-z]{2,3}$")]  # ISO 639 primary tag


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    q: str | None = Field(default=None, max_length=200)
    categories: list[Category] = Field(default_factory=list, max_length=4)
    area: str | None = Field(default=None, max_length=80)
    languages: list[LanguageCode] = Field(default_factory=list, max_length=10)
    modes: list[DeliveryMode] = Field(default_factory=list, max_length=3)
    fees: list[Literal["free", "sliding_scale", "fees_vary", "paid"]] = Field(
        default_factory=list, max_length=4
    )
    include_unknown: bool = False
    # "nearest" orders by distance from the ZIP code or town in `area` (ignored for counties).
    sort: Literal["relevance", "nearest"] = "relevance"
    page: int = Field(default=1, ge=1, le=1000)
    page_size: int = Field(default=20, ge=1, le=50)


class Reason(BaseModel):
    """A grounded explanation. The UI localizes code + params; never a percentage."""

    code: Literal[
        "serves_county",
        "serves_state",
        "serves_nation",
        "coverage_unknown",
        "language_listed",
        "language_unknown",
        "mode_available",
        "mode_unknown",
        "fee_matches",
        "fee_unknown",
        "category",
        "text_match",
    ]
    value: str | None = None


class AreaInfo(BaseModel):
    query: str
    counties: list[str]
    ambiguous: bool
    in_launch_region: bool
    kind: Literal["county", "city", "zip"] = "county"
    # True when distances are measured from this place: ZIP codes and towns, not counties.
    distances: bool = False
    # True when the ZIP code was found in the search words rather than the area field (D-042).
    from_query: bool = False


class ResultCard(BaseModel):
    id: int
    slug: str
    name: str
    organization: str
    # The provider's description, cut to its first sentence. summary_es only when the provider
    # publishes Spanish text itself.
    summary: str | None = None
    summary_es: str | None = None
    phone: str | None = None
    categories: list[Category]
    fee_status: FeeStatus
    languages: list[str] | None = Field(
        description="None means the provider has not listed languages"
    )
    delivery_modes: list[DeliveryMode] | None = Field(description="None means unknown")
    coverage: list[str] | None = Field(description="Area codes; None means coverage not listed")
    review_state: ReviewState
    checked_at: datetime | None
    reasons: list[Reason]
    dataset: str
    # Straight-line miles from the ZIP or town searched for to the nearest listed office (D-038).
    distance_miles: float | None = None
    points: list["MapPoint"] = Field(default_factory=list)


class MapPoint(BaseModel):
    lat: float
    lon: float
    label: str | None


class Relaxation(BaseModel):
    filter: Literal["categories", "area", "languages", "modes", "fees", "q", "include_unknown"]
    count: int


class SearchResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[ResultCard]
    area: AreaInfo | None
    relaxations: list[Relaxation]
    # Set when the words as typed matched nothing and a spelling correction did; the items
    # are then the results for this query.
    corrected_query: str | None = None
    # Set when no record matched every word and these results match at least half of them
    # (D-035); the UI says so.
    partial_match: bool = False
    # The order actually used: "nearest" falls back to "relevance" for a county or no area.
    sort: Literal["relevance", "nearest"] = "relevance"


class SourceCitation(BaseModel):
    url: str
    publisher: str
    retrieved_at: datetime | None
    excerpt: str | None
    supports: str | None


class Location(BaseModel):
    label: str | None
    address: str
    city: str
    county_code: str | None
    hours: str | None
    latitude: float | None = None
    longitude: float | None = None


class ResourceDetail(ResultCard):
    description: str
    description_es: str | None
    eligibility: str | None
    fee_details: str | None
    what_to_bring: list[str] | None
    email: str | None
    url: str | None
    organization_website: str | None
    locations: list[Location]
    sources: list[SourceCitation]
    source_retrieved_at: datetime | None
    link_checked_at: datetime | None
    source_checked_at: datetime | None
    human_reviewed_at: datetime | None
    publication_state: Literal["draft", "published", "archived"]
    version: int


class CorrectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: Literal[
        "phone", "hours", "address", "fees", "languages", "eligibility", "closed", "other"
    ]
    # Stripped before the length check, so a report of only spaces never reaches the queue.
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=2000)]


class CorrectionOut(BaseModel):
    id: int
    status: str


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str
    details: dict | None = None


class AuthInfo(BaseModel):
    """Where the browser signs in (Supabase Auth REST API or the local stand-in)."""

    url: str
    public_key: str | None = None


class Capabilities(BaseModel):
    mode: Literal["demo", "development", "production"]
    directory: bool
    accounts: bool
    assistant: bool
    documents: bool
    datasets: list[str]
    auth: AuthInfo | None = None
    assistant_external: str | None = None


class Health(BaseModel):
    status: Literal["ok", "degraded", "unavailable"]
    database: Literal["ok", "unavailable"]


# --- Assistant -----------------------------------------------------

AskLocale = Literal["en", "es", "fr", "ar"]
AskOutcome = Literal[
    "answered", "needs_clarification", "insufficient_evidence", "temporarily_unavailable"
]
ChunkSection = Literal["overview", "eligibility", "fees", "what_to_bring", "languages", "coverage"]


class AskRequest(BaseModel):
    """The question is used for this answer only: never logged, stored or cached."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=3, max_length=300)
    locale: AskLocale = "en"
    area: str | None = Field(default=None, max_length=80)


class AnswerCitation(BaseModel):
    source_id: str
    service_slug: str
    service_name: str
    organization: str
    section: ChunkSection
    # Language of the cited text ("en" provider English, "es" provider-published Spanish).
    text_locale: str
    source_url: str | None
    publisher: str | None
    checked_at: datetime | None
    review_state: ReviewState


class AnswerSection(BaseModel):
    text: str
    quote: str
    citations: list[AnswerCitation]


class AnswerStep(BaseModel):
    slug: str
    name: str
    organization: str
    action: Literal["contact", "visit", "call", "read"]
    phone: str | None


class AnswerResource(BaseModel):
    slug: str
    name: str
    organization: str


class Clarification(BaseModel):
    code: Literal["which_need", "which_area"]
    options: list[str]


class AskResponse(BaseModel):
    outcome: AskOutcome
    # The model's short answer in its own words, checked as far as free prose can be (D-060).
    # Only with an answered outcome and a live model; the quoted sections back it up.
    summary: str | None = None
    sections: list[AnswerSection]
    next_steps: list[AnswerStep]
    # Retrieved services, shown whenever no verified answer is available.
    resources: list[AnswerResource]
    limitations: list[str]
    clarification: Clarification | None
    area: AreaInfo | None
    provider: str
