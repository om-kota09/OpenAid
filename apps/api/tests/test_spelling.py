import pytest

from openaid_api import search as search_service
from tests.conftest import search, slugs


@pytest.fixture(autouse=True)
def _fresh_vocabulary():
    search_service._vocab_cache.clear()
    yield
    search_service._vocab_cache.clear()


@pytest.mark.parametrize(
    ("typed", "corrected", "expected"),
    [
        ("imigration", "immigration", "riverbend-immigration-consultations"),
        ("abogao", "abogado", "riverbend-immigration-consultations"),
        ("englsh classes", "english classes", "lantern-english-classes"),
        ("asilum", "asylum", "compass-asylum-information"),
        ("trabaho", "trabajo", "keystone-job-readiness"),
        ("avocta", "avocat", "riverbend-immigration-consultations"),
        ("helth insurance", "health insurance", "meadow-coverage-enrollment"),
    ],
)
def test_misspelled_words_are_corrected(client, typed, corrected, expected):
    res = search(client, q=typed)
    assert res["corrected_query"] == corrected
    assert expected in slugs(res)
    assert res["relaxations"] == []


def test_words_that_match_are_never_corrected(client):
    for q in ("lawyer", "medecin", "inmigrasion", "abogado"):
        res = search(client, q=q)
        assert res["total"] > 0
        assert res["corrected_query"] is None


def test_no_correction_when_nothing_close_or_nothing_found(client):
    for q in ("divorce lawyer", "xyzzy plumbing", "محامو طلاق"):
        res = search(client, q=q)
        assert res["total"] == 0
        assert res["corrected_query"] is None


def test_hidden_records_do_not_feed_corrections(client):
    res = search(client, q="renewl")
    assert "harbor-draft-program" not in slugs(res)
    assert "willow-closed-program" not in slugs(res)


def test_corrections_keep_the_other_filters(client):
    res = search(client, q="imigration", area="Will County")
    assert res["corrected_query"] == "immigration"
    assert slugs(res) and all(s != "riverbend-immigration-consultations" for s in slugs(res))
