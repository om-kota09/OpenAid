"""Check a provider's raw output before anything reaches a user.

Checks: JSON and schema, source IDs from the retrieved allowlist only, quoted text present in
a cited passage, next-step resources from the retrieved services only, no links or markup in
answer text. Citation existence is not proof of support; see docs/DECISIONS.md D-023.
"""

import json
import re
import unicodedata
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


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    out = "".join(c for c in decomposed if not unicodedata.combining(c))
    return out.replace("\u0629", "\u0647").replace("\u0649", "\u064a").replace("\u0640", "")


_DIGITS = re.compile(r"\d+")
# A number as written, with the separators a phone number, price or time uses inside it:
# "(312) 555-0115", "40.00", "6:30". Its digits must appear together in one passage.
_NUMBER = re.compile(r"\d+(?:(?:[-.:/]|\)? ?|\s)\d+)*")
_SENTENCE = re.compile(r"(?<=[.!?\u061f])\s+")
# Numbers written as words, in the four site languages (folded: no accents). A count of
# services is a number too: "three services" must be backed by the passages like "3" is.
# Left out: words with another common meaning ("once" in English, "neuf" = new, "ست").
_NUMBER_WORDS_TYPED = {
    **dict.fromkeys(["two", "dos", "deux", "اثنان", "اثنين", "اثنتان"], "2"),
    **dict.fromkeys(["three", "tres", "trois", "ثلاث", "ثلاثه"], "3"),
    **dict.fromkeys(["four", "cuatro", "quatre", "اربع", "اربعه"], "4"),
    **dict.fromkeys(["five", "cinco", "cinq", "خمس", "خمسه"], "5"),
    **dict.fromkeys(["six", "seis", "سته"], "6"),
    **dict.fromkeys(["seven", "siete", "sept", "سبع", "سبعه"], "7"),
    **dict.fromkeys(["eight", "ocho", "huit", "ثماني", "ثمانيه"], "8"),
    **dict.fromkeys(["nine", "nueve", "تسع", "تسعه"], "9"),
    **dict.fromkeys(["ten", "diez", "dix", "عشر", "عشره"], "10"),
    **dict.fromkeys(["eleven", "onze"], "11"),
    **dict.fromkeys(["twelve", "doce", "douze"], "12"),
    **dict.fromkeys(["thirteen", "trece", "treize"], "13"),
    **dict.fromkeys(["fourteen", "catorce", "quatorze"], "14"),
    **dict.fromkeys(["fifteen", "quince", "quinze"], "15"),
    **dict.fromkeys(["sixteen", "dieciseis", "dieciséis", "seize"], "16"),
    **dict.fromkeys(["seventeen", "diecisiete"], "17"),
    **dict.fromkeys(["eighteen", "dieciocho"], "18"),
    **dict.fromkeys(["nineteen", "diecinueve"], "19"),
    **dict.fromkeys(["twenty", "veinte", "vingt", "عشرون", "عشرين"], "20"),
    **{
        f"veinti{unit}": str(20 + n)
        for n, units in enumerate(
            [
                ["uno", "ún"],
                ["dos", "dós"],
                ["tres", "trés"],
                ["cuatro"],
                ["cinco"],
                ["seis", "séis"],
                ["siete"],
                ["ocho"],
                ["nueve"],
            ],
            start=1,
        )
        for unit in units
    },
    **dict.fromkeys(["thirty", "treinta", "trente", "ثلاثون", "ثلاثين"], "30"),
    **dict.fromkeys(["forty", "cuarenta", "quarante", "أربعون", "أربعين"], "40"),
    **dict.fromkeys(["fifty", "cincuenta", "cinquante", "خمسون", "خمسين"], "50"),
    **dict.fromkeys(["sixty", "sesenta", "soixante", "ستون", "ستين"], "60"),
    **dict.fromkeys(["seventy", "setenta", "سبعون", "سبعين"], "70"),
    **dict.fromkeys(["eighty", "ochenta", "ثمانون", "ثمانين"], "80"),
    **dict.fromkeys(["ninety", "noventa", "تسعون", "تسعين"], "90"),
    **dict.fromkeys(["hundred", "cien", "ciento", "cent", "مائه", "مئه"], "100"),
}
_WORDS = re.compile(r"[^\W\d_]+")
_ARABIC = re.compile(r"[\u0600-\u06ff]")
# Latin words are looked up with their accents ("très" is "very", not "tres"); Arabic ones folded.
_NUMBER_WORDS = {(_fold(w) if _ARABIC.search(w) else w): v for w, v in _NUMBER_WORDS_TYPED.items()}
# Arabic joins "and", "with", "for" and "so" to the next word: "وثلاث" is "and three".
_ARABIC_PREFIX = "وفبل"
_LINK_OR_MARKUP = re.compile(r"(https?://|www\.|<[a-z/!]|\]\(|javascript:)", re.IGNORECASE)
_SPACE = re.compile(r"\s+")
# Addresses written without a scheme: an email, or a name ending in a common web suffix.
_BARE_ADDRESS = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.-]+|\b[\w-]+\.(?:com|org|net|gov|edu|us|info|io)\b", re.IGNORECASE
)
SUMMARY_MAX = 900
# Model prose the checks removed in this process, so an evaluation can tell a summary that was
# dropped from one never written, and count listing sentences replaced by their quote.
summaries_dropped = 0
sentences_replaced = 0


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
    dropped = False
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
            dropped = answer.summary is not None
            answer = answer.model_copy(update={"sections": kept, "summary": None})
        else:
            problems += [f"sections.{i}: quote not found in the cited sources" for i in unquoted]
    if answer.outcome == "answered" and not answer.sections:
        problems.append("outcome answered needs at least one section")
    if problems:
        return None, problems
    global summaries_dropped, sentences_replaced
    if unquoted and dropped:
        summaries_dropped += 1
    if answer.summary is not None and not _summary_holds(answer, by_id):
        # Counted only where it would have been shown: an answer, with words in it.
        if answer.outcome == "answered" and answer.summary.strip():
            summaries_dropped += 1
        answer = answer.model_copy(update={"summary": None})
    # The model's sentence about each listing is shown beside its quote: held to the same
    # number and address checks as the summary, against that section's own sources. A sentence
    # that fails is replaced by the quote, which the page then shows alone.
    sections = []
    for s in answer.sections:
        if _prose_holds(s.text, [by_id[sid].text for sid in s.source_ids]):
            sections.append(s)
        else:
            sentences_replaced += 1
            sections.append(s.model_copy(update={"text": s.quote}))
    return answer.model_copy(update={"sections": sections}), []


def _ascii_digits(text: str) -> str:
    """Arabic-Indic and other decimal digits as 0-9, so "\u0663\u0661\u0662" matches "312"."""
    return "".join(
        str(unicodedata.decimal(c)) if c.isdecimal() and not c.isascii() else c for c in text
    )


def _numbers_hold(text: str, sources: list[str]) -> bool:
    """Every number in the text is backed by the sources, each whole and from one passage.

    A number of one digit group ("6", "40") must be a digit group of some passage. A number
    written with separators ("(312) 555-0115", "6:30") must appear with the same digits in one
    passage, whole or as its end (a local number without its area code), so it cannot be
    pieced together from groups of different passages. A number written as a word must
    appear as that word or as its digits.
    """
    sources = [_ascii_digits(src).translate(_PLAIN) for src in sources]
    text = _ascii_digits(text).translate(_PLAIN)
    per_passage = [set(_DIGITS.findall(src)) for src in sources]
    groups = set().union(*per_passage) if per_passage else set()
    whole = {re.sub(r"\D", "", n) for src in sources for n in _NUMBER.findall(src)}
    for written in _NUMBER.findall(text):
        digits = re.sub(r"\D", "", written)
        parts = _DIGITS.findall(written)
        if len(parts) == 1:
            if digits not in groups:
                return False
        elif len(digits) >= 7:
            # Phone-shaped: whole, or its end, in one passage.
            if not any(w == digits or w.endswith(digits) for w in whole):
                return False
        # A range, time or thousands ("18-24", "9:00", "1.200"): every part from one passage.
        elif not any(set(parts) <= own for own in per_passage):
            return False
    source_words = {_word_key(w) for src in sources for w in _WORDS.findall(src.casefold())}
    for word in _WORDS.findall(text.casefold()):
        key = _word_key(word)
        value = _NUMBER_WORDS.get(key)
        if value is None and _ARABIC.search(key) and key[:1] in _ARABIC_PREFIX:
            key = key[1:]
            value = _NUMBER_WORDS.get(key)
        if value is not None and key not in source_words and value not in groups:
            return False
    return True


def _word_key(word: str) -> str:
    return _fold(word) if _ARABIC.search(word) else word


def _prose_holds(text: str, sources: list[str]) -> bool:
    """No address of any kind, and every number is backed by the sources (_numbers_hold)."""
    if _LINK_OR_MARKUP.search(text) or _BARE_ADDRESS.search(text):
        return False
    return _numbers_hold(text, sources)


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
    if not _prose_holds(summary, [by_id[sid].text for sid in cited_ids]):
        return False
    # A sentence that names cited services is held to those services' own passages, so a
    # phone number or an age cannot move from one service to another. A period inside a name
    # ("St. Mary's") is not the end of a sentence.
    names = {by_id[c].service_name for c in cited_ids if len(by_id[c].service_name) >= 8}
    masked = summary
    for name in sorted(names, key=len, reverse=True):
        masked = re.sub(re.escape(name), name.replace(".", "\u2024"), masked, flags=re.IGNORECASE)
    for sentence in _SENTENCE.split(masked):
        said = _norm(sentence)
        named = {
            by_id[c].service_slug
            for c in cited_ids
            if by_id[c].service_name in names
            and _norm(by_id[c].service_name.replace(".", "\u2024")) in said
        }
        own = [by_id[c].text for c in cited_ids if by_id[c].service_slug in named]
        if named and not _numbers_hold(sentence, own):
            return False
    return True
