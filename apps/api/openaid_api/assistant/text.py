"""Language helpers shared by chunking and retrieval. Pure functions, no database access."""

import re

from ..geo import BARE_COUNTY_NAMES, CITY_ALIASES, COUNTY_ALIASES, COUNTY_NAMES
from ..lexicon import categories_for
from ..lexicon import fold as fold

_WORD = re.compile(r"[^\W_]+", re.UNICODE)


# Question words and generic filler in English, Spanish, French and Arabic (folded). Removing
# them keeps "where can I find help" from matching every record that contains "can" or "help".
STOPWORDS = frozenset(
    fold(word)
    for word in """
    a an and are as at be but by can could do does for from get go have how i if in is it
    its me my near need of on or our please some that the there this to want we what when
    where which who will with would you your help find looking look service services any
    about am there here best one someone somewhere give tell know nearby county counties
    us become becoming got getting finding learn learning practice practicing apply applying
    pay paying
    condado comte
    el la los las un una unos unas y o de del al en con por para que como donde cual
    quien cuando es son esta estan hay yo mi mis me necesito quiero busco ayuda puedo
    tengo cerca algun alguna servicio servicios sobre favor encontrar
    le les des du et ou au aux avec pour dans sur qui quoi ou comment est sont je mon ma
    mes besoin cherche trouver aide pres un une ai il y ya les la le avez vous
    nous peux veux voudrais ici quel quelle quels quelles proche
    في من الى على عن اين أين هل كيف ما ماذا لي عند قرب بالقرب انا يمكن يمكنني احتاج
    أحتاج اريد أريد ابحث أبحث مساعده مساعدة هناك اي أي بحاجه بحاجة الي اجد أجد احصل أحصل
    """.split()
)


def content_tokens(question: str, *, drop_place: bool = False, limit: int | None = 24) -> list[str]:
    """Folded content words of a question, in order, without duplicates or stopwords.

    With drop_place, words of a place named in the question are left out: geography is a
    filter, not a relevance signal.
    """
    skip: set[str] = set()
    place = place_in_question(question) if drop_place else None
    if place:
        skip = set(_key(place).split())
    seen: dict[str, None] = {}
    for word in _WORD.findall(fold(question)):
        if len(word) > 1 and word not in STOPWORDS and word not in skip and not word.isdigit():
            seen.setdefault(word, None)
    return list(seen)[:limit]


_ZIP = re.compile(r"\b\d{5}\b")


def zip_in_question(question: str) -> bool:
    return bool(_ZIP.search(question))


# Folded keyword prefixes that signal a category. Used to boost and to decide whether a
# short question is ambiguous; never used to exclude results.
CATEGORY_WORDS: dict[str, tuple[str, ...]] = {
    "legal": (
        "legal",
        "lawyer",
        "attorney",
        "immigra",
        "inmigra",
        "asylum",
        "asilo",
        "citizenship",
        "ciudadan",
        "naturaliz",
        "deport",
        "visa",
        "green card",
        "daca",
        "rights",
        "derechos",
        "abogad",
        "avocat",
        "juridi",
        "droits",
        "tps",
        "petition",
        "peticion",
    ),
    "health": (
        "health",
        "salud",
        "sante",
        "clinic",
        "clinica",
        "doctor",
        "medic",
        "insurance",
        "seguro",
        "coverage",
        "cobertura",
        "medicaid",
        "hospital",
        "dentist",
        "prescription",
    ),
    "employment": (
        "job",
        "jobs",
        "work",
        "employ",
        "empleo",
        "trabajo",
        "travail",
        "emploi",
        "resume",
        "curriculum",
        "career",
        "carrera",
        "hiring",
        "wage",
        "salario",
    ),
    "language_learning": (
        "english",
        "ingles",
        "anglais",
        "esl",
        "class",
        "clase",
        "cours",
        "literacy",
        "tutor",
        "conversation",
        "conversacion",
        "civics",
        "civica",
    ),
    "housing": (
        "housing",
        "eviction",
        "evict",
        "landlord",
        "tenant",
        "rent",
        "shelter",
        "homeless",
        "vivienda",
        "desalojo",
        "renta",
        "alquiler",
        "logement",
        "loyer",
    ),
    "food": ("food", "pantry", "groceries", "hungry", "meal", "comida", "alimento", "nourriture"),
    "benefits": ("benefit", "snap", "tanf", "beneficio", "prestation"),
    "safety": ("violence", "abuse", "abusive", "violencia", "maltrato", "violences"),
}


def detect_categories(question: str) -> list[str]:
    folded = fold(question)
    found = [cat for cat, words in CATEGORY_WORDS.items() if any(w in folded for w in words)]
    extra = categories_for(_WORD.findall(folded))
    return found + [c for c in extra if c not in found]


# Questions about one person's own case: the assistant helps find qualified services and
# never decides eligibility or outcomes.
_CASE_SPECIFIC = re.compile(
    fold(
        r"\b(do i qualify|am i eligible|can i get|will i (be|get)|should i|my case|my status|"
        r"(do|does|would|will) (we|he|she|they|my \w+) qualify|"
        r"(are we|is (he|she|my \w+)) eligible|"
        r"^can (an? |the )?(undocumented|immigrants?|refugees?|asylum seekers?|non-?citizens?|"
        r"people without (papers|status|documents))\b[^?]{0,40}\b(get|receive|apply|use|qualify)|"
        r"califico|califica|soy elegible|es elegible|puedo (obtener|recibir|pedir|solicitar)|"
        r"tengo derecho|tienen? derecho|me van a|mi caso|debo|"
        r"suis-je|puis-je|ai-je droit|a-t-(il|elle) droit|ont-ils droit|est-ce que je peux|"
        r"est-ce que je suis|admissible|mon cas)\b|"
        # Arabic without a closing \b, so feminine and plural endings match ("مؤهلة").
        r"هل انا مؤهل|هل نحن مؤهل|هل يحق ل|هل يمكنني الحصول|هل استطيع الحصول|حالتي"
    )
)
# Narrower: the question asks for a decision about qualifying. Here the model's own words are
# not shown at all (D-061), so ordinary "where can I get…" questions must not match.
_ASKS_FOR_DECISION = re.compile(
    fold(
        r"\b(qualif(y|ies|ied)|eligib\w*|califico|califica|calificar|elegible|"
        r"tengo derecho|tienen? derecho|ai-je droit|a-t-(il|elle) droit|ont-ils droit|"
        r"admissible|"
        r"^can (an? |the )?(undocumented|immigrants?|refugees?|asylum seekers?|non-?citizens?|"
        r"people without (papers|status|documents))\b[^?]{0,40}\b(get|receive|apply|use))\b|"
        r"مؤهل|مستحق|هل يحق ل"
    )
)


def is_case_specific(question: str) -> bool:
    return bool(_CASE_SPECIFIC.search(fold(question)))


def asks_for_decision(question: str) -> bool:
    return bool(_ASKS_FOR_DECISION.search(fold(question)))


def _key(text: str) -> str:
    return " ".join(_WORD.findall(fold(text)))


# Some bare county names ("Will", "Cook", "Lake", and in Arabic "ويل", "كوك", "ليك") are
# ordinary words, so those need "county", "condado", "comté" or "مقاطعة" next to them.
# Cities, the other counties and every qualified spelling match alone.
AMBIGUOUS_COUNTY_WORDS = {"will", "cook", "lake", "ويل", "كوك", "ليك"}
_PLACES: dict[str, str] = {alias: city for alias, city in CITY_ALIASES.items()}
for _alias, _code in COUNTY_ALIASES.items():
    if _alias in BARE_COUNTY_NAMES and _alias in AMBIGUOUS_COUNTY_WORDS:
        continue
    # "co" is too short to trust inside a sentence ("will co-sign").
    if _alias.endswith((" co", " cnty")):
        continue
    _PLACES[_alias] = COUNTY_NAMES[_code]


def place_in_question(question: str) -> str | None:
    """A known city or county named in the question, longest match first."""
    folded = f" {_key(question)} "
    for key in sorted(_PLACES, key=len, reverse=True):
        if f" {key} " in folded:
            return _PLACES[key]
    return None
