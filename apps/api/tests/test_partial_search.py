"""Partial matching when nothing matches every word (D-035)."""

from openaid_api.search import partial_possible, word_groups
from tests.conftest import search, slugs


def test_filler_and_intent_words_are_not_required():
    assert word_groups("help finding a job near me") == [word_groups("job")[0]]
    assert len(word_groups("I want to learn English")) == 1


def test_preference_words_rank_but_never_exclude():
    # "cheap" is a preference; the clinic search is the same with or without it.
    assert len(word_groups("cheap clinic")) == 1


def test_long_queries_fall_back_to_partial_matches_and_say_so(client):
    res = search(client, q="I need a lawyer for my immigration case please")
    assert res["total"] > 0 and res["partial_match"] is True
    assert "riverbend-immigration-consultations" in slugs(res)


def test_exact_matches_are_not_marked_partial(client):
    res = search(client, q="immigration lawyer")
    assert res["total"] > 0 and res["partial_match"] is False


def test_two_word_queries_never_go_partial():
    # Half of two words is one: "divorce lawyer" would list immigration lawyers (D-028).
    assert not partial_possible("divorce lawyer")
    assert partial_possible("lawyer for my immigration case")


def test_unserved_needs_still_find_nothing(client):
    for q in ("divorce lawyer", "lawyer for my divorce and custody"):
        res = search(client, q=q)
        assert res["total"] == 0 and res["partial_match"] is False


def test_partial_matches_keep_the_other_filters(client):
    res = search(client, q="I need a lawyer for my immigration case", area="Will County")
    assert res["total"] > 0
    coverage = {"serves_county", "serves_state", "serves_nation"}
    assert all(coverage & {r["code"] for r in c["reasons"]} for c in res["items"])


def test_few_exact_matches_widen_and_full_matches_stay_first(client, monkeypatch):
    from openaid_api import search as search_service

    # Exact matches only (widening switched off).
    monkeypatch.setattr(search_service, "PARTIAL_BELOW", 0)
    exact = search(client, q="immigration lawyer consultations")
    assert 0 < exact["total"] < 3 and exact["partial_match"] is False
    # With the real threshold the search widens, and the full matches still lead.
    monkeypatch.setattr(search_service, "PARTIAL_BELOW", 3)
    wide = search(client, q="immigration lawyer consultations")
    assert wide["partial_match"] is True and wide["total"] > exact["total"]
    assert slugs(wide)[: exact["total"]] == slugs(exact)
