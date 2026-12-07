import pytest

from openaid_api.lexicon import alternatives, categories_for, concept_for, fold
from openaid_api.search import translated_query
from tests.conftest import search, slugs

LEGAL = "riverbend-immigration-consultations"
ENGLISH = "lantern-english-classes"
CLINIC = "foxriver-family-clinic"
JOBS = "keystone-job-readiness"


@pytest.mark.parametrize(
    ("word", "concept"),
    [
        ("avocat", "lawyer"),
        ("abogados", "lawyer"),
        ("محامي", "lawyer"),
        ("المحامي", "lawyer"),
        ("والمحامي", "lawyer"),
        ("médecin", "doctor"),
        ("طبيب", "doctor"),
        ("anglais", "english"),
        ("الإنجليزية", "english"),
        ("emploi", "job"),
        ("وظيفة", "job"),
        ("gratuits", "free"),
    ],
)
def test_words_map_to_concepts(word, concept):
    found = concept_for(fold(word))
    assert found is not None and found.key == concept


def test_unrelated_words_map_to_nothing():
    for word in ("voiture", "divorce", "شقة", "bicicleta", "work"):
        assert concept_for(fold(word)) is None


def test_alternatives_keep_the_typed_word_first():
    assert alternatives("avocat")[0] == "avocat"
    assert "inglés" in alternatives("anglais")
    assert "ingles" in alternatives("anglais", folded=True)
    assert "inglés" not in alternatives("anglais", folded=True)


def test_categories_for_words():
    assert categories_for(["avocat", "gratuit"]) == ["legal"]
    assert categories_for(["طبيب"]) == ["health"]


def test_every_content_word_stays_required():
    required, _ = translated_query("divorce lawyer")
    assert required.startswith("(divorce) & (lawyer")


def test_unknown_arabic_words_stay_required_except_filler():
    required, _ = translated_query("محامي طلاق")
    assert "طلاق" in required


def test_arabic_filler_is_dropped_and_known_words_kept():
    required, _ = translated_query("دروس اللغة الإنجليزية")
    assert "اللغه" not in required
    assert "english" in required and "class" in required


def test_plain_words_stay_required_as_typed():
    # Unknown words are required exactly as typed; filler such as "help" is dropped (D-035).
    assert translated_query("walk-in hours") == ("(walk) & (hours)", "walk | hours")
    assert translated_query("help finding a job")[0].count("&") == 0


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("avocat", LEGAL),
        ("avocat immigration", LEGAL),
        ("محامي", LEGAL),
        ("محامي هجرة", LEGAL),
        ("cours d'anglais", ENGLISH),
        ("دروس اللغة الإنجليزية", ENGLISH),
        ("médecin", CLINIC),
        ("طبيب", CLINIC),
        ("emploi", JOBS),
        ("وظيفة", JOBS),
        ("clases de inglés", ENGLISH),
        ("lawyer", LEGAL),
    ],
)
def test_directory_search_across_languages(client, q, expected):
    assert expected in slugs(search(client, q=q))


def test_translation_does_not_loosen_required_words(client):
    assert search(client, q="divorce lawyer")["total"] == 0
    assert search(client, q="محامي طلاق")["total"] == 0
    assert search(client, q="avocat voiture")["total"] == 0


def test_translated_matches_stay_in_their_category(client):
    res = search(client, q="médecin")
    assert res["total"] > 0
    assert all("health" in item["categories"] for item in res["items"])
