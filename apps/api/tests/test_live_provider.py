"""OpenAI-compatible provider (Groq by default, D-033), with the HTTP call faked."""

import json

import httpx
import pytest
from pydantic import SecretStr

from openaid_api.assistant import providers
from openaid_api.assistant.providers import OpenAICompatibleProvider
from openaid_api.assistant.service import AskContext, ask
from openaid_api.config import ConfigError, Mode, Settings, get_settings
from openaid_api.db import get_engine
from openaid_api.schemas import AskRequest

KEY = "gsk_test_not_real"


def _provider() -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        "https://api.groq.test/openai/v1", "test-model", KEY, 5.0, "Groq"
    )


def _ask(db, provider, question="English classes", locale="en"):
    ctx = AskContext(db, get_engine(), get_settings(), provider, locale=locale)
    return ask(ctx, AskRequest(question=question, locale=locale, area=None))


class FakeGroq:
    """Stands in for httpx.post; records what would have been sent."""

    def __init__(self, reply=None, status=200, exc: Exception | None = None):
        self.reply, self.status, self.exc = reply, status, exc
        self.calls: list[dict] = []

    def __call__(self, url, headers, json, timeout):  # noqa: A002 - mirrors httpx.post
        self.calls.append({"url": url, "headers": headers, "json": json, "timeout": timeout})
        if self.exc:
            raise self.exc
        content = self.reply(json) if callable(self.reply) else self.reply
        body = {"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 321}}
        return httpx.Response(self.status, json=body)


def _quote_first_passage(payload: dict) -> str:
    """A well-behaved model: quotes the first passage it was given, verbatim."""
    user = payload["messages"][1]["content"]
    line = next(ln for ln in user.splitlines() if ln.startswith("[c"))
    source_id = line[1 : line.index("]")]
    slug = line.split("service=")[1].split(" ")[0]
    passage = line.split(": ", 1)[1]
    quote = passage[:50]
    return json.dumps(
        {
            "outcome": "answered",
            "sections": [
                {"text": "This service offers it.", "quote": quote, "source_ids": [source_id]}
            ],
            "next_steps": [{"resource_id": slug, "action": "contact"}],
            "limitations": [],
            "clarifying_question": None,
        }
    )


def test_a_valid_reply_becomes_a_cited_answer(db, monkeypatch):
    fake = FakeGroq(_quote_first_passage)
    monkeypatch.setattr(providers.httpx, "post", fake)
    r = _ask(db, _provider())
    assert r.outcome == "answered"
    assert r.sections and r.sections[0].citations
    call = fake.calls[0]
    assert call["url"] == "https://api.groq.test/openai/v1/chat/completions"
    assert call["headers"] == {"Authorization": f"Bearer {KEY}"}
    assert call["json"]["temperature"] == 0
    assert call["json"]["response_format"] == {"type": "json_object"}


def test_only_the_question_and_passages_are_sent(db, monkeypatch):
    fake = FakeGroq(_quote_first_passage)
    monkeypatch.setattr(providers.httpx, "post", fake)
    _ask(db, _provider(), question="English classes in the evening")
    messages = fake.calls[0]["json"]["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    user = messages[1]["content"]
    assert user.startswith("Question: English classes in the evening")
    assert all(ln.startswith("[c") for ln in user.split("Passages:\n", 1)[1].splitlines() if ln)


def test_invented_quotes_are_rejected_then_services_still_shown(db, monkeypatch):
    invented = json.dumps(
        {
            "outcome": "answered",
            "sections": [
                {
                    "text": "Free for everyone.",
                    "quote": "Free for everyone, no ID needed",
                    "source_ids": ["c1"],
                }
            ],
            "next_steps": [],
            "limitations": [],
            "clarifying_question": None,
        }
    )
    fake = FakeGroq(invented)
    monkeypatch.setattr(providers.httpx, "post", fake)
    r = _ask(db, _provider())
    assert r.sections == [] and r.resources
    assert "answer_not_verified" in r.limitations
    assert len(fake.calls) == 2  # the first call plus one repair attempt
    assert "rejected" in fake.calls[1]["json"]["messages"][1]["content"]


@pytest.mark.parametrize(
    ("fake", "code"),
    [
        (FakeGroq("{}", status=429), "provider_rate_limited"),
        (FakeGroq(exc=httpx.ReadTimeout("slow")), "provider_timeout"),
        (FakeGroq("{}", status=500), "provider_unavailable"),
        (FakeGroq(exc=httpx.ConnectError("down")), "provider_unavailable"),
    ],
    ids=["429", "timeout", "500", "offline"],
)
def test_provider_failures_quote_the_matched_services_instead(db, monkeypatch, fake, code):
    # D-047: the visitor gets the listings' own words, marked as such, not an empty answer.
    monkeypatch.setattr(providers.httpx, "post", fake)
    r = _ask(db, _provider())
    assert r.outcome == "answered" and r.provider == "extractive-local"
    assert "quotes_only" in r.limitations and code not in r.limitations
    assert r.resources and all(s.quote and s.citations for s in r.sections)


def test_config_needs_model_and_key_and_https():
    base = {"mode": Mode.development, "assistant_provider": "openai_compatible"}
    with pytest.raises(ConfigError):
        Settings(**base, assistant_model="m").validate_for_mode()
    with pytest.raises(ConfigError):
        Settings(
            **base,
            assistant_model="m",
            assistant_api_key=SecretStr("k"),
            assistant_api_base="http://api.example.org/v1",
        ).validate_for_mode()
    # A local server such as Ollama may use plain http.
    Settings(
        **base,
        assistant_model="m",
        assistant_api_key=SecretStr("k"),
        assistant_api_base="http://localhost:11434/v1",
    ).validate_for_mode()


def test_the_key_is_not_in_settings_output():
    s = Settings(assistant_api_key=SecretStr(KEY))
    assert KEY not in repr(s) and KEY not in s.model_dump_json()
