"""Answer providers behind one bounded interface.

A provider receives the question and an allowlist of retrieved passages and returns raw JSON
text. Nothing it returns is trusted: `validation.py` checks every field before use.

Only deterministic local providers exist today. A live model provider needs an explicit
live-integration switch and an approved budget; it would plug in
here with `billable = True` so every call goes through the budget reservation.
"""

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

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


class ScriptedProvider:
    """Test double: replays scripted outputs or raises scripted errors, in order."""

    def __init__(
        self,
        outputs: list[str | ProviderError | Callable[[ProviderRequest], str]],
        *,
        billable: bool = False,
        tokens: int = 100,
        name: str = "scripted",
    ):
        self.outputs = list(outputs)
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
