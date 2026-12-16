"""Answer providers behind one bounded interface.

A provider receives the question and an allowlist of retrieved passages and returns raw JSON
text. Nothing it returns is trusted: `validation.py` checks every field before use.

The deterministic local provider needs nothing. The OpenAI-compatible provider (D-033) is
switched on explicitly in settings and is `billable`, so every call goes through the daily
budget reservation.
"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

import httpx

from .retrieval import Passage


class ProviderError(Exception):
    """Base class; `code` is shown to users as a limitation, never the raw message."""

    code = "provider_unavailable"


class ProviderTimeout(ProviderError):
    code = "provider_timeout"


class ProviderRateLimited(ProviderError):
    code = "provider_rate_limited"


class ProviderNotConfigured(ProviderError):
    code = "provider_unavailable"


@dataclass(frozen=True)
class ProviderRequest:
    question: str
    locale: str
    passages: list[Passage]
    # Set on the single repair attempt: what the validator rejected last time.
    repair_errors: list[str] = field(default_factory=list)


class AnswerProvider(Protocol):
    name: str
    billable: bool

    def estimate_tokens(self, request: ProviderRequest) -> int: ...

    def generate(self, request: ProviderRequest) -> tuple[str, int]:
        """Return (raw JSON text, tokens actually used)."""
        ...


@runtime_checkable
class SearchWordsProvider(Protocol):
    """A provider that can also suggest search words when no listing matched (D-045)."""

    def estimate_search_tokens(self, question: str) -> int: ...

    def search_words(self, question: str) -> tuple[str, int]: ...


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _lead(text: str, limit: int = 280) -> str:
    """The first one or two sentences of `text`, as an exact substring of it."""
    t = text.strip()
    ends = [m.start() for m in _SENTENCE_END.finditer(t)] + [len(t)]
    if len(ends) > 1 and ends[1] <= limit:
        return t[: ends[1]]
    return t[: min(ends[0], limit)]


class ExtractiveProvider:
    """Deterministic local provider: quotes the best passage of each top service.

    It never writes new claims, so every section is the provider's own published wording
    (or a structured field sentence) with its source ID.
    """

    name = "extractive-local"
    billable = False
    max_services = 3

    def estimate_tokens(self, request: ProviderRequest) -> int:
        return 0

    def generate(self, request: ProviderRequest) -> tuple[str, int]:
        sections: list[dict] = []
        steps: list[dict] = []
        seen: list[str] = []
        for p in request.passages:
            if p.service_slug in seen or len(seen) >= self.max_services:
                continue
            seen.append(p.service_slug)
            quote = _lead(p.text)
            sections.append({"text": quote, "quote": quote, "source_ids": [p.id]})
            steps.append({"resource_id": p.service_slug, "action": "contact"})
        body = {
            "outcome": "answered" if sections else "insufficient_evidence",
            "sections": sections,
            "next_steps": steps,
            "limitations": [],
            "clarifying_question": None,
        }
        return json.dumps(body), 0


LANGUAGE_NAMES = {"en": "English", "es": "Spanish", "fr": "French", "ar": "Arabic"}
# Free tiers budget tokens per minute (Groq: 8,000), counting the prompt and the requested
# output, so passages are trimmed and the output allowance is kept small.
PASSAGE_CHARS = 700
MAX_OUTPUT_TOKENS = 900

SYSTEM_PROMPT = "\n".join(
    [
        "You help people find services in OpenAid, a directory for immigrants and newcomers.",
        "You may use ONLY the numbered passages you are given. Reply with one JSON object",
        "and nothing else, in exactly this shape:",
        '{"outcome": "answered" | "needs_clarification" | "insufficient_evidence",',
        ' "summary": "..." | null,',
        ' "sections": [{"text": "...", "quote": "...", "source_ids": ["c1"]}],',
        ' "next_steps": [{"resource_id": "<service slug>",',
        '                 "action": "contact" | "visit" | "call" | "read"}],',
        ' "limitations": [],',
        ' "clarifying_question": null}',
        "Rules:",
        '- "summary" answers the question directly in 2 to 4 plain sentences in {language},',
        "  the way a helpful person would: which services can help and what they offer.",
        "  Use only facts from the passages you cite in sections. Copy any phone number,",
        "  price, time or age exactly as the passage has it, and do not count services.",
        '  Use null when the outcome is not "answered".',
        '- "quote" is copied exactly, word for word, from ONE passage you cite.',
        "  Never change or translate it.",
        '- "text" is one or two plain sentences in {language} saying what the quote means',
        "  for the question. Add no facts that are not in the quote.",
        '- Never give legal or medical advice, in "summary" or in "text".',
        "- At most 4 sections, one per relevant service.",
        "- Use only the given source IDs and service slugs.",
        "- No links, no markdown, no HTML.",
        '- If no passage answers the question, use "insufficient_evidence" with no sections.',
        "- If the person asks whether they qualify, say what the passages say and add",
        '  "no_eligibility_determination" to "limitations". Never decide eligibility.',
        "  A passage about a service that gives information or help on that very matter",
        "  answers such a question: say what the service offers, so they can ask it.",
        "  A passage that says who a service is for (for example, people facing removal)",
        "  also answers it: quote that passage and say who the service says it serves, so",
        "  they can contact it. Do not say whether this person fits that description.",
        "- If you answer in a language other than English and the quotes are English, add",
        '  "provider_text_in_english" to "limitations".',
    ]
)

# D-045: when no listing shares a word with the question, the model rewrites it as directory
# search words. It sees only the question, which the Ask page already says is sent to Groq.
SEARCH_PROMPT = "\n".join(
    [
        "OpenAid is a directory of services for immigrants and newcomers: legal and immigration",
        "help, health care, housing, food, public benefits, jobs, English and citizenship",
        "classes, and safety. A person described their situation in their own words, and no",
        "listing matched them. Write the 2 to 6 English words a listing for the service they",
        "need would most likely use. Name the kind of service, not the person's details, and",
        "add no places. Reply with one JSON object and nothing else:",
        '{"search": "..."}',
        'If they are not asking for a service, reply {"search": ""}.',
    ]
)
SEARCH_MAX_TOKENS = 300


class OpenAICompatibleProvider:
    """Calls a chat-completions API (Groq by default, D-033).

    Only the question and the retrieved passages are sent. The reply is untrusted text:
    validation checks the schema, the source IDs and that every quote is in its passage.
    `billable` is True so the daily call and token caps apply, which keeps a free tier's
    rate limits from being exceeded.
    """

    billable = True

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        timeout: float,
        label: str,
        reasoning_effort: str | None = None,
    ):
        # Reasoning models (such as gpt-oss) spend output tokens thinking; "low" keeps that
        # inside the output allowance.
        self.reasoning_effort = reasoning_effort
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._api_key = api_key
        self.timeout = timeout
        self.name = f"{label.lower()}:{model}"

    def _messages(self, request: ProviderRequest) -> list[dict]:
        language = LANGUAGE_NAMES.get(request.locale, "English")
        lines = [f"Question: {request.question}", "", "Passages:"]
        for p in request.passages:
            lines.append(
                f"[{p.id}] service={p.service_slug} ({p.service_name}), "
                f"section={p.section}: {p.text[:PASSAGE_CHARS]}"
            )
        if request.repair_errors:
            lines += ["", "Your previous reply was rejected for these reasons:"]
            lines += [f"- {e}" for e in request.repair_errors]
            lines.append("Reply again with corrected JSON.")
        return [
            {"role": "system", "content": SYSTEM_PROMPT.replace("{language}", language)},
            {"role": "user", "content": "\n".join(lines)},
        ]

    def estimate_tokens(self, request: ProviderRequest) -> int:
        chars = sum(len(m["content"]) for m in self._messages(request))
        return chars // 3 + MAX_OUTPUT_TOKENS

    def generate(self, request: ProviderRequest) -> tuple[str, int]:
        text, used = self._complete(self._messages(request), MAX_OUTPUT_TOKENS)
        return text, used or self.estimate_tokens(request)

    def estimate_search_tokens(self, question: str) -> int:
        return (len(SEARCH_PROMPT) + len(question)) // 3 + SEARCH_MAX_TOKENS

    def search_words(self, question: str) -> tuple[str, int]:
        messages = [
            {"role": "system", "content": SEARCH_PROMPT},
            {"role": "user", "content": question},
        ]
        text, used = self._complete(messages, SEARCH_MAX_TOKENS)
        return text, used or self.estimate_search_tokens(question)

    def _complete(self, messages: list[dict], max_tokens: int) -> tuple[str, int]:
        try:
            r = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    **(
                        {"reasoning_effort": self.reasoning_effort} if self.reasoning_effort else {}
                    ),
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0,
                    "max_tokens": max_tokens,
                    "response_format": {"type": "json_object"},
                },
                timeout=self.timeout,
            )
        except httpx.TimeoutException:
            raise ProviderTimeout() from None
        except httpx.HTTPError:
            raise ProviderError() from None
        if r.status_code == 429:
            raise ProviderRateLimited()
        if r.status_code >= 400:
            raise ProviderError()
        try:
            data = r.json()
            text = data["choices"][0]["message"]["content"] or ""
            used = int(data.get("usage", {}).get("total_tokens") or 0)
        except (ValueError, KeyError, IndexError, TypeError):
            raise ProviderError() from None
        return text, used


class ScriptedProvider:
    """Test double: replays scripted outputs or raises scripted errors, in order."""

    def __init__(
        self,
        outputs: list[str | ProviderError | Callable[[ProviderRequest], str]],
        *,
        billable: bool = False,
        tokens: int = 100,
        name: str = "scripted",
        searches: list[str | ProviderError] | None = None,
    ):
        self.outputs = list(outputs)
        # None: the provider cannot suggest search words, like the extractive one.
        self.searches = None if searches is None else list(searches)
        self.search_questions: list[str] = []
        self.billable = billable
        self.tokens = tokens
        self.name = name
        self.requests: list[ProviderRequest] = []

    def estimate_tokens(self, request: ProviderRequest) -> int:
        return self.tokens

    def generate(self, request: ProviderRequest) -> tuple[str, int]:
        self.requests.append(request)
        if not self.outputs:
            raise ProviderError("no scripted output left")
        item = self.outputs.pop(0)
        if isinstance(item, ProviderError):
            raise item
        text = item(request) if callable(item) else item
        return text, self.tokens

    def estimate_search_tokens(self, question: str) -> int:
        return self.tokens

    def search_words(self, question: str) -> tuple[str, int]:
        if self.searches is None:
            raise ProviderNotConfigured()
        self.search_questions.append(question)
        if not self.searches:
            raise ProviderError("no scripted search left")
        item = self.searches.pop(0)
        if isinstance(item, ProviderError):
            raise item
        return item, self.tokens
