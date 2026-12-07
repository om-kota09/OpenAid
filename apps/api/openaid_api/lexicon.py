"""Cross-language search vocabulary (docs/DECISIONS.md D-026).

Records are written in English, sometimes with provider-published Spanish. People search in
English, Spanish, French and Arabic. This hand-curated table maps the words people use for
each kind of help to the words records use, so "avocat", "محامي" and "abogado" all reach
records about lawyers. It is applied at query time only and never changes what a record says.

A trigger is an exact folded word, or a prefix when it ends in "*". Arabic words are also
matched without the article and the short prefixes that attach to it ("المحامي" is "محامي").
Terms are the words records use, written as they appear (with Spanish accents); callers fold
them when they search accent-folded text.

Only unambiguous words belong here, as triggers and as terms ("clinic" is not a health term:
records also say "legal clinic"). When a word could mean two kinds of help, leave it out:
a missed match is visible as "no results", a wrong one sends someone to the wrong office.
"""

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class Concept:
    key: str
    category: str | None
    terms: tuple[str, ...]
    triggers: tuple[str, ...]


def _c(key: str, category: str | None, terms: str, triggers: str) -> Concept:
    return Concept(key, category, tuple(terms.split()), tuple(triggers.split()))


CONCEPTS: tuple[Concept, ...] = (
    _c(
        "lawyer",
        "legal",
        "lawyer attorney abogado legal",
        "lawyer* attorney* abogad* avocat* juriste* محام* محامي*",
    ),
    _c(
        "legal",
        "legal",
        "legal",
        "legal juridique* juridico* juridica* قانون* قانوني*",
    ),
    _c(
        "immigration",
        "legal",
        "immigration inmigración",
        "immigra* inmigra* هجره مهاجر*",
    ),
    _c(
        "asylum",
        "legal",
        "asylum asilo refugee",
        "asylum asilo asile refugee* refugiad* refugie* لجوء لاجئ* اللجوء",
    ),
    _c(
        "citizenship",
        "legal",
        "citizenship naturalization ciudadanía",
        "citizen* naturaliz* naturalis* ciudadan* citoyen* nationalite جنسيه تجنس*",
    ),
    _c(
        "rights",
        "legal",
        "rights derechos",
        "rights derechos droits حقوق حقوقي",
    ),
    _c(
        "doctor",
        "health",
        "doctor médico health salud",
        "doctor* medico* medecin* clinic* clinique* طبيب* عياده* دكتور",
    ),
    _c(
        "health",
        "health",
        "health salud",
        "health salud sante soins hospital* hopital* صحه صحي صحيه مستشفى",
    ),
    _c(
        "insurance",
        "health",
        "insurance seguro coverage medicaid",
        "insurance seguro assurance mutuelle تامين",
    ),
    _c(
        "job",
        "employment",
        "job employment empleo trabajo career",
        "job jobs empleo* trabajo* emploi* travail boulot وظيف* شغل عمل",
    ),
    _c(
        "resume",
        "employment",
        "resume currículum",
        "resume* curriculum* cv سيره",
    ),
    _c(
        "wage",
        "employment",
        "wage salario",
        "wage* salario* salaire* اجر اجور راتب",
    ),
    _c(
        "english",
        "language_learning",
        "english inglés esl",
        "english ingles anglais esl انجليزي* انكليزي*",
    ),
    _c(
        "class",
        "language_learning",
        "class classes clases course courses",
        "class classes clase* cours classe* lecon* درس دروس صف فصل فصول",
    ),
    _c(
        "free",
        None,
        "free gratis",
        "free gratis gratuit* gratuita* gratuito* مجان* مجاني*",
    ),
    _c(
        "bills",
        None,
        "bill bills cost costs expenses",
        "bill bills factura* facture* فاتوره فواتير",
    ),
    # Categories added with D-036.
    _c(
        "housing",
        "housing",
        "housing rent eviction tenant vivienda",
        "housing evict* landlord* tenant* vivienda* desalojo* inquilin* logement* expulsion "
        "locataire* سكن ايجار اخلاء",
    ),
    _c(
        "rent",
        "housing",
        "rent rental renta alquiler",
        "rent renta alquiler* loyer* ايجار",
    ),
    _c(
        "shelter",
        "housing",
        "shelter refugio albergue",
        "shelter* homeless* refugio* albergue* abri hebergement* sansabri ماوى ملجا مشرد*",
    ),
    _c(
        "food",
        "food",
        "food pantry groceries comida alimentos",
        "food pantry pantries grocer* hungry hunger comida* despensa* alimento* nourriture* "
        "banquealimentaire طعام غذاء",
    ),
    _c(
        "snap",
        "benefits",
        "snap benefits stamps",
        "snap foodstamps stamps cupones estampillas",
    ),
    _c(
        "domestic_violence",
        "safety",
        "violence abuse",
        "violence violencia* abus* maltrat* violences عنف",
    ),
    # Everyday English (and matching Spanish/French) for what records say formally (D-035).
    _c(
        "deportation",
        "legal",
        "deportation removal deportación",
        "deport* deportac* expuls* ترحيل",
    ),
    _c(
        "detention",
        "legal",
        "detained detention detenido",
        "detain* detention* detenid* detencion* detenu* احتجاز محتجز*",
    ),
    _c(
        "work_permit",
        "legal",
        "authorization permit",
        "permit permits permiso* autorizacion* authorization*",
    ),
    _c(
        "dental",
        "health",
        "dental dentist",
        "dentist* dental* teeth tooth dentista* dentaire* اسنان",
    ),
    _c(
        "affordable",
        None,
        "free affordable discount",
        "cheap* afford* barato* barata* abordable* pascher رخيص*",
    ),
    _c(
        "evening",
        None,
        "evening",
        "night* evening* evenings noche* soir* مساء* ليل*",
    ),
    _c(
        "literacy",
        "language_learning",
        "reading literacy",
        "reading literacy leer lectura alfabetiz* lecture alphabetis* قراءه",
    ),
)

_ARABIC = re.compile(r"[؀-ۿ]")
# Attached conjunction/prepositions and the article, longest first: "والمحامي" -> "محامي".
_ARABIC_PREFIXES = ("وال", "بال", "لل", "فال", "كال", "ال")


def fold(text: str) -> str:
    """Lowercase and strip accents and Arabic vowel marks; normalise Arabic letter variants."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    out = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    # Alef forms fold to bare alef through NFKD; also fold teh marbuta and alef maksura.
    return out.replace("ة", "ه").replace("ى", "ي").replace("ـ", "")


def is_arabic(word: str) -> bool:
    return bool(_ARABIC.search(word))


def _forms(word: str) -> list[str]:
    forms = [word]
    if is_arabic(word):
        for prefix in _ARABIC_PREFIXES:
            if word.startswith(prefix) and len(word) - len(prefix) >= 2:
                forms.append(word[len(prefix) :])
        if word.startswith("و") and len(word) > 3:
            forms.append(word[1:])
    return forms


def _matches(form: str, trigger: str) -> bool:
    if trigger.endswith("*"):
        return form.startswith(fold(trigger[:-1]))
    return form == fold(trigger)


def concept_for(word: str) -> Concept | None:
    """The concept a single folded word names, if any."""
    for form in _forms(fold(word)):
        for concept in CONCEPTS:
            if any(_matches(form, t) for t in concept.triggers):
                return concept
    return None


def alternatives(word: str, *, folded: bool = False) -> list[str]:
    """The word itself plus the record words for its concept, without duplicates."""
    concept = concept_for(word)
    words = [word, *(concept.terms if concept else ())]
    if folded:
        words = [fold(w) for w in words]
    else:
        words = [*words, *(fold(w) for w in words)]
    return list(dict.fromkeys(words))


# Arabic words that add nothing to a directory search, like "service" in English ("دروس
# اللغة الإنجليزية" is "classes [of] the English language"). Any other Arabic word the
# vocabulary does not know stays required, so the search finds nothing rather than dropping
# it: "محامي طلاق" (divorce lawyer) must not list immigration lawyers.
ARABIC_FILLER = frozenset(fold(w) for w in ("لغة", "خدمة", "خدمات"))


def is_filler(word: str) -> bool:
    return any(form in ARABIC_FILLER for form in _forms(fold(word)))


def categories_for(words: list[str]) -> list[str]:
    found: dict[str, None] = {}
    for word in words:
        concept = concept_for(word)
        if concept and concept.category:
            found.setdefault(concept.category, None)
    return list(found)


# Whole words from the vocabulary above that a misspelling may be corrected to. Prefix
# triggers are stems ("abogad"), which would read as a misspelling themselves.
SPELLING_WORDS: frozenset[str] = frozenset(
    fold(w)
    for w in (
        [t for c in CONCEPTS for t in c.triggers if not t.endswith("*") and not is_arabic(t)]
        + [t for c in CONCEPTS for t in c.terms]
        + """avocat avocats medecin medecins emploi asile citoyennete gratuit gratuite clinique
        assurance salaire abogado abogados medico medicos empleo trabajo ciudadania refugiado
        refugee refugees immigration inmigracion naturalization lawyer lawyers attorney
        doctor doctors clinic clinics""".split()
    )
)
