"""Text and WhatsApp access (D-039): parsing, replies, Twilio signatures, privacy, limits."""

import logging

import pytest

from openaid_api import texting
from openaid_api.config import ConfigError, Settings, get_settings
from openaid_api.texting import detect_locale, parse, reply_for, twilio_signature

TOKEN = "test-twilio-auth-token-0123456789"
WEBHOOK = "https://openaid.test/v1/texting/twilio"


@pytest.fixture
def settings() -> Settings:
    return get_settings().model_copy(
        update={
            "texting_enabled": True,
            "twilio_auth_token": TOKEN,
            "texting_webhook_url": WEBHOOK,
            "public_site_url": "https://openaid.test",
        }
    )


@pytest.fixture
def enabled(monkeypatch, settings):
    monkeypatch.setattr(texting, "get_settings", lambda: settings)
    return settings


def post(client, body: str, sender: str = "+13125550000", token: str = TOKEN, **extra):
    params = {"From": sender, "To": "+13125559999", "Body": body, **extra}
    signature = twilio_signature(token, WEBHOOK, params)
    return client.post("/v1/texting/twilio", data=params, headers={"X-Twilio-Signature": signature})


@pytest.mark.parametrize(
    ("body", "need", "place"),
    [
        ("lawyer in Aurora", "lawyer", "Aurora"),
        ("I need a lawyer in Kane County", "I need a lawyer", "Kane County"),
        ("english classes Joliet", "english classes", "Joliet"),
        ("abogado en Elgin", "abogado", "Elgin"),
        ("avocat à Wheaton", "avocat", "Wheaton"),
        ("food 60120", "food", "60120"),
        ("food near 60120-1234", "food", "60120"),
        ("job help west chicago", "job help", "west chicago"),
        ("Kane County", "", "Kane County"),
        ("lawyer in Springfield", "lawyer", "Springfield"),
        ("help with rent", "help with rent", None),
    ],
)
def test_parse_need_and_place(body, need, place):
    assert parse(body) == texting.ParsedText(need, place)


@pytest.mark.parametrize(
    ("body", "locale"),
    [
        ("lawyer in Aurora", "en"),
        ("necesito abogado en Aurora", "es"),
        ("besoin d'un avocat à Aurora", "fr"),
        ("محامي في Aurora", "ar"),
    ],
)
def test_reply_language_follows_the_message(body, locale):
    assert detect_locale(body) == locale


def test_reply_lists_top_services_with_phone_and_link(db, settings):
    reply = reply_for(db, settings, "immigration lawyer in Kane County")
    lines = reply.splitlines()
    assert lines[0].startswith("2 found for Kane County")
    assert "1. Immigration legal consultations - (312) 555-0101" in lines
    assert "https://openaid.test/en/resources/riverbend-immigration-consultations" in lines
    assert len(reply) <= texting.MAX_REPLY_CHARS


def test_coverage_decides_results_not_wording(db, settings):
    # Cook-only clinics never appear for Kane County, whatever the words.
    reply = reply_for(db, settings, "workers rights clinic in Kane County")
    assert "Workers' rights legal clinic" not in reply


def test_more_link_carries_category_and_area_but_not_the_words(db, settings):
    reply = reply_for(db, settings, "lawyer in Cook County")
    more = next(line for line in reply.splitlines() if line.startswith("More: "))
    assert more == "More: https://openaid.test/en/resources?area=Cook+County&category=legal"
    assert "lawyer" not in more


def test_spanish_reply(db, settings):
    reply = reply_for(db, settings, "necesito clases de ingles en Kane County")
    assert "resultados en Kane County" in reply
    assert "https://openaid.test/es/resources/" in reply


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        ("help", "text what you need and where"),
        ("AYUDA", "escriba qué necesita y dónde"),
        ("rent help", "Where are you?"),
        ("lawyer in Springfield", "We don't recognize that place"),
        ("lawyer 99999", "couldn't use that ZIP code"),
        ("lawyer in Waukegan", "Cook, DuPage, Kane and Will counties for now"),
        ("Joliet", "What do you need help with in Joliet?"),
        ("zzqx qqzz in Joliet", "No listings matched"),
    ],
)
def test_guidance_replies(db, settings, body, expected):
    assert expected in reply_for(db, settings, body)


def test_zip_code_finds_its_county_and_gives_distances(db, settings):
    # 60505 is in Kane County only (Census ZIP table, D-038).
    reply = reply_for(db, settings, "immigration lawyer 60505")
    assert reply.startswith("2 found for 60505")
    lines = reply.splitlines()
    assert "1. Immigration legal consultations - (312) 555-0101 - 0.3 mi" in lines
    # The statewide hotline lists no office near there, so no distance is claimed.
    assert "2. Statewide immigration legal hotline - (312) 555-0102" in lines


def test_city_in_several_counties_says_so(db, settings):
    reply = reply_for(db, settings, "legal hotline in Aurora")
    assert "Aurora is in more than one county" in reply


def test_city_in_several_counties_with_nothing_covering_all_asks_for_the_county(db, settings):
    reply = reply_for(db, settings, "job in Aurora")
    assert reply.startswith("Aurora is in more than one county. Which county are you in?")


def test_no_links_without_a_public_site(db, settings):
    no_site = settings.model_copy(update={"public_site_url": None})
    reply = reply_for(db, no_site, "immigration lawyer in Kane County")
    assert "http" not in reply


def test_webhook_answers_signed_requests_with_twiml(client, enabled):
    r = post(client, "immigration lawyer in Kane County")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/xml")
    assert r.text.startswith('<?xml version="1.0" encoding="UTF-8"?><Response><Message>')
    assert "Immigration legal consultations" in r.text


def test_webhook_escapes_xml(client, enabled, monkeypatch):
    monkeypatch.setattr(texting, "reply_for", lambda *a: "<b>&</b>")
    assert "<Message>&lt;b&gt;&amp;&lt;/b&gt;</Message>" in post(client, "help").text


def test_webhook_rejects_bad_or_missing_signatures(client, enabled):
    assert post(client, "help", token="wrong-token-wrong-token-0000").status_code == 403
    r = client.post("/v1/texting/twilio", data={"From": "+13125550000", "Body": "help"})
    assert r.status_code == 403
    # A signed request whose parameters were changed in transit fails too.
    params = {"From": "+13125550000", "Body": "help"}
    signature = twilio_signature(TOKEN, WEBHOOK, params)
    r = client.post(
        "/v1/texting/twilio",
        data={**params, "Body": "lawyer in Aurora"},
        headers={"X-Twilio-Signature": signature},
    )
    assert r.status_code == 403
    r = client.post(
        "/v1/texting/twilio",
        data=params,
        headers={"X-Twilio-Signature": "ñ".encode("latin-1") * 28},
    )
    assert r.status_code == 403


def test_webhook_is_off_by_default(client):
    assert get_settings().texting_enabled is False
    params = {"From": "+13125550000", "Body": "help"}
    r = client.post(
        "/v1/texting/twilio",
        data=params,
        headers={"X-Twilio-Signature": twilio_signature(TOKEN, WEBHOOK, params)},
    )
    assert r.status_code == 404


def test_whatsapp_senders_work_the_same(client, enabled):
    r = post(client, "help", sender="whatsapp:+13125550000")
    assert "text what you need and where" in r.text


def test_rate_limit_per_sender_goes_quiet(client, enabled, monkeypatch):
    monkeypatch.setattr(enabled, "texting_rate_per_hour", 2)
    monkeypatch.setattr("openaid_api.ratelimit.get_settings", lambda: enabled)
    for _ in range(2):
        assert "<Message>" in post(client, "help", sender="+13125551111").text
    limited = post(client, "help", sender="+13125551111")
    assert limited.status_code == 200
    assert "<Message>" not in limited.text
    # Someone else is not affected.
    assert "<Message>" in post(client, "help", sender="+13125552222").text


def test_message_and_number_are_never_stored_or_logged(client, enabled, db, caplog):
    caplog.set_level(logging.DEBUG)
    post(client, "eviction lawyer in Kane County", sender="+13125553333")
    assert "+13125553333" not in caplog.text
    assert "eviction" not in caplog.text
    from sqlalchemy import text

    keys = db.execute(text("SELECT key FROM rate_limit_buckets")).scalars().all()
    assert all("3125553333" not in k for k in keys)


def test_config_requires_token_and_https_webhook():
    with pytest.raises(ConfigError, match="TWILIO_AUTH_TOKEN"):
        Settings(texting_enabled=True, texting_webhook_url=WEBHOOK).validate_for_mode()
    with pytest.raises(ConfigError, match="WEBHOOK_URL"):
        Settings(
            texting_enabled=True,
            twilio_auth_token=TOKEN,
            texting_webhook_url="http://openaid.test/v1/texting/twilio",
        ).validate_for_mode()
    Settings(
        texting_enabled=True, twilio_auth_token=TOKEN, texting_webhook_url=WEBHOOK
    ).validate_for_mode()


def test_cli_prints_the_reply(db, monkeypatch, capsys):
    from openaid_api import cli

    monkeypatch.setattr(cli, "sessionmaker", lambda bind: lambda: db)
    assert cli.main(["text", "help"]) == 0
    assert "text what you need and where" in capsys.readouterr().out
