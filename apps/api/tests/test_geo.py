import pytest

from openaid_api.assistant.text import place_in_question
from openaid_api.geo import UnknownArea, ZipNotSupported, resolve_area
from tests.conftest import search


@pytest.mark.parametrize(
    ("typed", "counties"),
    [
        ("Kane County", ("IL-kane",)),
        ("kane co", ("IL-kane",)),
        ("Cook County, Illinois", ("IL-cook",)),
        ("Condado de Kane", ("IL-kane",)),
        ("condado kane", ("IL-kane",)),
        ("Comté de Kane", ("IL-kane",)),
        ("Comté du DuPage", ("IL-dupage",)),
        ("Du Page", ("IL-dupage",)),
        ("مقاطعة كين", ("IL-kane",)),
        ("مقاطعة Kane", ("IL-kane",)),
        ("شيكاغو", ("IL-cook", "IL-dupage")),
        ("Chicago, IL", ("IL-cook", "IL-dupage")),
        ("Naperville IL", ("IL-dupage", "IL-will")),
        ("Saint Charles", ("IL-kane", "IL-dupage")),
        ("St Charles", ("IL-kane", "IL-dupage")),
        ("St. Charles", ("IL-kane", "IL-dupage")),
        ("IL-will", ("IL-will",)),
    ],
)
def test_place_names_in_every_language(typed, counties):
    assert resolve_area(typed).counties == counties


def test_unknown_places_and_zips_still_ask_for_a_county():
    for typed in ("Springfield", "Kane Street", "condado de Los Angeles", "IL"):
        with pytest.raises(UnknownArea):
            resolve_area(typed)
    with pytest.raises(ZipNotSupported):
        resolve_area("90210")  # not an Illinois ZIP


def test_illinois_zips_resolve_from_the_census_table():
    one = resolve_area("60612")
    assert (one.counties, one.ambiguous, one.kind) == (("IL-cook",), False, "zip")
    assert one.point is not None and 41 < one.point[0] < 43
    split = resolve_area("60120")  # Elgin: Cook and Kane
    assert split.ambiguous and set(split.counties) == {"IL-cook", "IL-kane"}


@pytest.mark.parametrize(
    ("question", "place"),
    [
        ("trabajo en el condado de DuPage", "DuPage County"),
        ("emploi dans le comté de Will", "Will County"),
        ("أبحث عن عمل في مقاطعة كين", "Kane County"),
        ("عمل في شيكاغو", "chicago"),
        ("lawyer in saint charles", "st. charles"),
        ("will co-sign", None),
        ("I will go", None),
        ("ويل", None),
    ],
)
def test_places_named_in_questions(question, place):
    assert place_in_question(question) == place


def test_directory_accepts_spanish_and_arabic_county_names(client):
    english = search(client, area="Kane County")
    for typed in ("Condado de Kane", "مقاطعة كين", "Comté de Kane"):
        res = search(client, area=typed)
        assert res["area"]["counties"] == ["IL-kane"]
        assert res["total"] == english["total"]


def test_curated_towns_carry_a_census_point_for_distances():
    from openaid_api.geo import CITY_COUNTIES

    for city in CITY_COUNTIES:
        point = resolve_area(city).point
        assert point is not None, city
        assert 36.9 < point[0] < 42.6 and -91.6 < point[1] < -87.0, city
    aurora = resolve_area("Aurora, IL").point
    assert aurora is not None and abs(aurora[0] - 41.76) < 0.05
    # Spellings that resolve to the same town share its point; counties have none.
    assert resolve_area("Saint Charles").point == resolve_area("St. Charles").point
    assert resolve_area("Kane County").point is None


def test_an_illinois_zip_is_found_among_search_words():
    from openaid_api.geo import split_zip

    assert split_zip("food pantry 60608") == ("60608", "food pantry")
    assert split_zip("help near 60505-1234 please") == ("60505", "help near please")
    assert split_zip("60123") == ("60123", "")
    # Other numbers stay as typed: not Illinois, too long, or part of a longer number.
    assert split_zip("lawyer 90210") == (None, "lawyer 90210")
    assert split_zip("case 606081234") == (None, "case 606081234")
