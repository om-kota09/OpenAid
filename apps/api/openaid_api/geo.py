"""Coarse, manually curated area resolution. No geocoding provider is needed.

A place resolves to one or more county codes. Cities that span several
counties resolve to all of them and are flagged ambiguous, so the UI can
ask the person which county they are in instead of guessing.

ZIP codes resolve through a table built from official Census files (never from
memory; scripts/build_zip_table.py, D-038). A ZIP that spans counties is ambiguous
like a city, and a code that is not an Illinois ZIP still asks for a county (D-006).
ZIPs and curated cities also carry a Census point to measure distances from (D-040).
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .lexicon import fold

LAUNCH_COUNTIES = ("IL-cook", "IL-dupage", "IL-kane", "IL-will")

COUNTY_NAMES = {
    "IL-cook": "Cook County",
    "IL-dupage": "DuPage County",
    "IL-kane": "Kane County",
    "IL-will": "Will County",
    "IL-kendall": "Kendall County",
    "IL-lake": "Lake County",
    "IL-mchenry": "McHenry County",
}

# Municipalities in or near the launch region and the counties they lie in.
CITY_COUNTIES: dict[str, tuple[str, ...]] = {
    "chicago": ("IL-cook", "IL-dupage"),
    "aurora": ("IL-kane", "IL-dupage", "IL-will", "IL-kendall"),
    "naperville": ("IL-dupage", "IL-will"),
    "joliet": ("IL-will", "IL-kendall"),
    "elgin": ("IL-kane", "IL-cook"),
    "bolingbrook": ("IL-will", "IL-dupage"),
    "wheaton": ("IL-dupage",),
    "carol stream": ("IL-dupage",),
    "west chicago": ("IL-dupage",),
    "addison": ("IL-dupage",),
    "evanston": ("IL-cook",),
    "cicero": ("IL-cook",),
    "skokie": ("IL-cook",),
    "berwyn": ("IL-cook",),
    "des plaines": ("IL-cook",),
    "oak park": ("IL-cook",),
    "st. charles": ("IL-kane", "IL-dupage"),
    "carpentersville": ("IL-kane",),
    "batavia": ("IL-kane", "IL-dupage"),
    "geneva": ("IL-kane",),
    "romeoville": ("IL-will",),
    "plainfield": ("IL-will", "IL-kendall"),
    "waukegan": ("IL-lake",),
}


@dataclass(frozen=True)
class ResolvedArea:
    query: str
    counties: tuple[str, ...]
    ambiguous: bool
    in_launch_region: bool
    kind: str  # county | city | zip
    # Where distances are measured from: the ZIP's or town's Census internal point (D-038, D-040).
    # Counties have none; they are too large for "about N miles" to mean anything.
    point: tuple[float, float] | None = None

    @property
    def state(self) -> str:
        return "IL"


class UnknownArea(ValueError):
    pass


class ZipNotSupported(ValueError):
    """A five-digit code that is not an Illinois ZIP in the Census table."""


_CENSUS = json.loads((Path(__file__).parent / "data" / "il_zip.json").read_text(encoding="utf-8"))

# Illinois ZIP Code Tabulation Areas: counties by land share, and an internal point (D-038).
ZIPS: dict[str, dict] = _CENSUS["zips"]


# Arabic spellings people are likely to type. Transliterations vary, so several are listed;
# they are unreviewed drafts and need review by a fluent speaker (docs/DECISIONS.md D-027).
_ARABIC_COUNTY_NAMES: dict[str, tuple[str, ...]] = {
    "IL-cook": ("كوك",),
    "IL-dupage": ("دوبيج", "دو بيج", "دوبيدج", "دو بيدج"),
    "IL-kane": ("كين",),
    "IL-will": ("ويل",),
    "IL-kendall": ("كندال", "كيندال"),
    "IL-lake": ("ليك",),
    "IL-mchenry": ("ماكهنري", "ماك هنري"),
}
_ARABIC_CITY_NAMES: dict[str, str] = {
    "شيكاغو": "chicago",
    "شيكاجو": "chicago",
    "أورورا": "aurora",
    "نابرفيل": "naperville",
    "جولييت": "joliet",
    "جوليت": "joliet",
    "إلجين": "elgin",
}

_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_TRAILING_STATE = {"il", "ill", "illinois", "usa"}


def normalize_place(value: str) -> str:
    """Folded words of a place name, without a trailing state and with "saint" as "st"."""
    words = _WORD.findall(fold(value).replace(".", "").replace("'", ""))
    while len(words) > 1 and words[-1] in _TRAILING_STATE:
        words.pop()
    if words and words[0] == "saint":
        words[0] = "st"
    return " ".join(words)


def _county_forms(name: str) -> list[str]:
    return [
        name,
        f"{name} county",
        f"{name} co",
        f"{name} cnty",
        f"county of {name}",
        f"condado de {name}",
        f"condado {name}",
        f"comte de {name}",
        f"comte du {name}",
        f"comte {name}",
        f"مقاطعه {name}",
    ]


# Every accepted spelling of a county, normalised, and the county it names. "Bare" names (no
# "county" or "condado") are listed separately because some are ordinary words.
COUNTY_ALIASES: dict[str, str] = {}
BARE_COUNTY_NAMES: dict[str, str] = {}
for _code, _name in COUNTY_NAMES.items():
    _bases = {normalize_place(_name.removesuffix(" County"))}
    if _code == "IL-dupage":
        _bases.add("du page")
    _bases.update(normalize_place(n) for n in _ARABIC_COUNTY_NAMES.get(_code, ()))
    for _base in _bases:
        BARE_COUNTY_NAMES[_base] = _code
        for _form in _county_forms(_base):
            COUNTY_ALIASES[normalize_place(_form)] = _code

# Every accepted spelling of a city, normalised, and its key in CITY_COUNTIES.
CITY_ALIASES: dict[str, str] = {normalize_place(city): city for city in CITY_COUNTIES}
CITY_ALIASES.update({normalize_place(ar): city for ar, city in _ARABIC_CITY_NAMES.items()})
CITY_ALIASES.update(
    {"saint" + alias[2:]: city for alias, city in CITY_ALIASES.items() if alias.startswith("st ")}
)


# Census internal points of incorporated towns, by normalised name (D-040). Only the curated
# cities above resolve to counties; this only adds where to measure distances from.
TOWN_POINTS: dict[str, tuple[float, float]] = {
    normalize_place(name): (p["lat"], p["lon"]) for name, p in _CENSUS["towns"].items()
}


_ZIP_WORD = re.compile(r"(?<!\d)(\d{5})(?:-\d{4})?(?!\d)")


def split_zip(text: str) -> tuple[str | None, str]:
    """An Illinois ZIP code typed among the search words, and the words without it (D-042).

    "food pantry 60608" -> ("60608", "food pantry"). Only codes in the Census table count, so
    other numbers (a case number, a street number) stay as typed.
    """
    for match in _ZIP_WORD.finditer(text):
        if match.group(1) in ZIPS:
            rest = (text[: match.start()] + " " + text[match.end() :]).strip()
            return match.group(1), re.sub(r"\s+", " ", rest)
    return None, text


def resolve_area(value: str) -> ResolvedArea:
    raw = value.strip()
    key = raw.lower()
    if not key:
        raise UnknownArea(raw)
    if key.startswith("il-") and f"IL-{key[3:]}" in COUNTY_NAMES:
        code = f"IL-{key[3:]}"
        return ResolvedArea(raw, (code,), False, code in LAUNCH_COUNTIES, "county")
    if key.isdigit() and len(key) == 5:
        entry = ZIPS.get(key)
        if entry is None:
            raise ZipNotSupported(raw)
        counties = tuple(entry["counties"])
        return ResolvedArea(
            raw,
            counties,
            ambiguous=len(counties) > 1,
            in_launch_region=any(c in LAUNCH_COUNTIES for c in counties),
            kind="zip",
            point=(entry["lat"], entry["lon"]),
        )
    place = normalize_place(raw)
    if place in COUNTY_ALIASES:
        code = COUNTY_ALIASES[place]
        return ResolvedArea(raw, (code,), False, code in LAUNCH_COUNTIES, "county")
    if place in CITY_ALIASES:
        city = CITY_ALIASES[place]
        counties = CITY_COUNTIES[city]
        return ResolvedArea(
            raw,
            counties,
            ambiguous=len(counties) > 1,
            in_launch_region=any(c in LAUNCH_COUNTIES for c in counties),
            kind="city",
            point=TOWN_POINTS.get(normalize_place(city)),
        )
    raise UnknownArea(raw)
