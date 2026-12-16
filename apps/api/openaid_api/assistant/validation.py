"""Check a provider's raw output before anything reaches a user.

Checks: JSON and schema, source IDs from the retrieved allowlist only, quoted text present in
a cited passage, next-step resources from the retrieved services only, no links or markup in
answer text. Citation existence is not proof of support; see docs/DECISIONS.md D-023.
"""

import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .retrieval import Passage

Outcome = Literal["answered", "needs_clarification", "insufficient_evidence"]
LimitationCode = Literal[
    "no_eligibility_determination",
    "sources_conflict",
    "stale_source",
    "provider_text_in_english",
    "coverage_unknown",
    "provider_timeout",
    "provider_rate_limited",
    "provider_unavailable",
    "budget_exhausted",
    "answer_not_verified",
    "no_matching_services",
    "search_reworded",
    "quotes_only",
    "outside_launch_region",
    "demo_data",
]


class DraftSection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=600)
    quote: str = Field(min_length=1, max_length=600)
    source_ids: list[str] = Field(min_length=1, max_length=4)


class DraftStep(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: str = Field(max_length=160)
    action: Literal["contact", "visit", "call", "read"]


class DraftAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Outcome
    # A short answer in the model's own words, shown above the quoted sections (D-060).
    summary: str | None = None
    sections: list[DraftSection] = Field(default_factory=list, max_length=4)
    next_steps: list[DraftStep] = Field(default_factory=list, max_length=5)
    limitations: list[LimitationCode] = Field(default_factory=list, max_length=6)
    clarifying_question: str | None = Field(default=None, max_length=300)

    @field_validator("summary", mode="before")
    @classmethod
    def _summary_is_optional(cls, value: object) -> object:
        # A malformed summary is dropped later, not a reason to reject the checked quotes.
        return value if value is None or isinstance(value, str) else None


_DIGITS = re.compile(r"\d+")
_LINK_OR_MARKUP = re.compile(r"(https?://|www\.|<[a-z/!]|\]\(|javascript:)", re.IGNORECASE)
_SPACE = re.compile(r"\s+")
# Addresses written without a scheme: an email, or a name ending in a common web suffix.
_BARE_ADDRESS = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.-]+|\b[\w-]+\.(?:com|org|net|gov|edu|us|info|io)\b", re.IGNORECASE
)
SUMMARY_MAX = 900


# Models often type a typographic dash, curly quote or no-break space where the listing has the
# plain character ("crime\u2011victim"); that is the same quote, not an altered one.
_PLAIN = str.maketrans(
    {
        **{c: "-" for c in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212"},
        **{c: "'" for c in "\u2018\u2019\u201b\u2032"},
        **{c: '"' for c in "\u201c\u201d\u201f\u2033"},
        **{c: " " for c in "\u00a0\u2007\u202f"},
        "\u200b": None,
    }
)


def _norm(text: str) -> str:
    return _SPACE.sub(" ", text.translate(_PLAIN)).strip().casefold()


def validate(raw: str, passages: list[Passage]) -> tuple[DraftAnswer | None, list[str]]:
    """Return (answer, []) when valid, else (None, problems). Problems never echo raw text."""
    try:
        answer = DraftAnswer.model_validate(json.loads(raw))
    except json.JSONDecodeError:
        return None, ["output is not valid JSON"]
    except ValidationError as exc:
        return None, [f"schema: {'.'.join(map(str, e['loc']))} {e['type']}" for e in exc.errors()]

    by_id = {p.id: p for p in passages}
    services = {p.service_slug for p in passages}
    problems: list[str] = []
    unquoted: list[int] = []
    for i, section in enumerate(answer.sections):
        unknown = [sid for sid in section.source_ids if sid not in by_id]
        if unknown:
            problems.append(f"sections.{i}: source IDs not in the retrieved allowlist")
            continue
        if not any(_norm(section.quote) in _norm(by_id[sid].text) for sid in section.source_ids):
            unquoted.append(i)
        for field_name in ("text", "quote"):
            if _LINK_OR_MARKUP.search(getattr(section, field_name)):
                problems.append(f"sections.{i}.{field_name}: links or markup are not allowed")
    for i, step in enumerate(answer.next_steps):
        if step.resource_id not in services:
            problems.append(f"next_steps.{i}: resource not among the retrieved services")
    if answer.clarifying_question and _LINK_OR_MARKUP.search(answer.clarifying_question):
        problems.append("clarifying_question: links or markup are not allowed")
    if unquoted:
        # A section whose quote is not in its sources is dropped, not shown (D-055). The rest of
        # the answer stands only if at least one verified section is left.
        kept = [s for i, s in enumerate(answer.sections) if i not in unquoted]
        if kept:
            # The summary may describe a dropped section's service, whose listing is no longer
            # on the page, so it goes too.
            answer = answer.model_copy(update={"sections": kept, "summary": None})
        else:
            problems += [f"sections.{i}: quote not found in the cited sources" for i in unquoted]
    if answer.outcome == "answered" and not answer.sections:
        problems.append("outcome answered needs at least one section")
    if problems:
        return None, problems
    if answer.summary is not None and not _summary_holds(answer, by_id):
        answer = answer.model_copy(update={"summary": None})
    # The model's sentence about each listing is shown beside its quote: held to the same
    # number and address checks as the summary, against that section's own sources. A sentence
    # that fails is replaced by the quote, which the page then shows alone.
    sections = [
        s
        if _prose_holds(s.text, " ".join(by_id[sid].text for sid in s.source_ids))
        else s.model_copy(update={"text": s.quote})
        for s in answer.sections
    ]
    return answer.model_copy(update={"sections": sections}), []


def _prose_holds(text: str, sources: str) -> bool:
    """No address of any kind, and every number appears as a whole number in the sources."""
    if _LINK_OR_MARKUP.search(text) or _BARE_ADDRESS.search(text):
        return False
    source_numbers = set(_DIGITS.findall(sources))
    return all(number in source_numbers for number in _DIGITS.findall(text))


def _summary_holds(answer: DraftAnswer, by_id: dict[str, Passage]) -> bool:
    """Keep the model's own summary only where it can be checked at all (D-060).

    Free prose can't be matched word for word, so the summary is held to what can be checked:
    it belongs to an answer with verified sections, has no links or markup, and every number
    in it (a phone number, a price, an hour, an age) appears in a passage those sections cite.
    A summary that fails is dropped; the quoted sections still stand.
    """
    summary = (answer.summary or "").strip()
    if (
        answer.outcome != "answered"
        or not answer.sections
        or not summary
        or len(summary) > SUMMARY_MAX
    ):
        return False
    cited_ids = {sid for s in answer.sections for sid in s.source_ids}
    # Naming a retrieved service the answer does not cite would put a claim on the page with
    # no listing under it.
    said = _norm(summary)
    for p in by_id.values():
        if p.id not in cited_ids and not any(
            by_id[c].service_slug == p.service_slug for c in cited_ids
        ):
            if len(p.service_name) >= 8 and _norm(p.service_name) in said:
                return False
    return _prose_holds(summary, " ".join(by_id[sid].text for sid in cited_ids))
