"""Text and WhatsApp access through Twilio (docs/DECISIONS.md D-039).

Someone texts what they need and where ("food pantry in Aurora", "abogado 60120") and gets
the top listings back in the same message thread. The reply is returned as TwiML in the
webhook response, so OpenAid itself never calls out to send a message; Twilio delivers the
reply on the conversation the person started.

Privacy: the message text and phone number are never stored or logged. The sender is only
used, salted and hashed, as a rate-limit key. Links back to the site carry the category and
area only, never the words someone typed (the web app keeps free text out of URLs too).

Off by default. It turns on only with the Twilio auth token and the exact public webhook URL,
because every request must carry a valid X-Twilio-Signature for that URL.
"""

import base64
import hashlib
import hmac
import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from sqlalchemy.orm import Session

from . import ratelimit
from . import search as search_service
from .config import Settings, get_settings
from .db import get_session
from .geo import (
    COUNTY_NAMES,
    LAUNCH_COUNTIES,
    ResolvedArea,
    UnknownArea,
    ZipNotSupported,
    resolve_area,
)
from .lexicon import categories_for, fold, is_arabic
from .models import Service
from .schemas import SearchRequest

router = APIRouter()

MAX_RESULTS = 3
# One SMS segment is 160 GSM characters (70 with accents or Arabic); stay within a few.
MAX_REPLY_CHARS = 600

Locale = str

# Draft translations; they need review by fluent speakers before launch (D-039).
MESSAGES: dict[str, dict[Locale, str]] = {
    "help": {
        "en": 'OpenAid: text what you need and where, like "food pantry in Aurora" or '
        '"lawyer 60120". Free listings for Cook, DuPage, Kane and Will counties. '
        "Reply STOP to stop.",
        "es": 'OpenAid: escriba qué necesita y dónde, por ejemplo "comida en Aurora" o '
        '"abogado 60120". Servicios en los condados de Cook, DuPage, Kane y Will. '
        "Responda STOP para no recibir más.",
        "fr": 'OpenAid : écrivez ce dont vous avez besoin et où, par exemple "avocat à '
        'Aurora" ou "nourriture 60120". Comtés de Cook, DuPage, Kane et Will. '
        "Répondez STOP pour arrêter.",
        "ar": 'OpenAid: اكتب ما تحتاجه وأين، مثل "محامي في Aurora" أو "طعام 60120". '
        "خدمات في مقاطعات Cook وDuPage وKane وWill. أرسل STOP للإيقاف.",
    },
    "ask_place": {
        "en": 'Where are you? Add a city, county or ZIP code, like "{need} in Joliet".',
        "es": "¿Dónde está? Agregue una ciudad, condado o código postal, por ejemplo "
        '"{need} en Joliet".',
        "fr": "Où êtes-vous ? Ajoutez une ville, un comté ou un code postal, par exemple "
        '"{need} à Joliet".',
        "ar": 'أين أنت؟ أضف مدينة أو مقاطعة أو رمزًا بريديًا، مثل "{need} في Joliet".',
    },
    "ask_need": {
        "en": "What do you need help with in {place}? For example: food, rent, lawyer, doctor.",
        "es": "¿Con qué necesita ayuda en {place}? Por ejemplo: comida, renta, abogado, médico.",
        "fr": "De quoi avez-vous besoin à {place} ? Par exemple : nourriture, loyer, avocat.",
        "ar": "بماذا تحتاج المساعدة في {place}؟ مثلًا: طعام، إيجار، محامي، طبيب.",
    },
    "unknown_place": {
        "en": "We don't recognize that place. Send a city, county or Illinois ZIP code, "
        "like Joliet or Kane County.",
        "es": "No reconocemos ese lugar. Envíe una ciudad, condado o código postal de "
        "Illinois, como Joliet o Kane County.",
        "fr": "Nous ne reconnaissons pas ce lieu. Envoyez une ville, un comté ou un code "
        "postal de l'Illinois, comme Joliet ou Kane County.",
        "ar": "لا نعرف هذا المكان. أرسل مدينة أو مقاطعة أو رمزًا بريديًا في إلينوي، مثل "
        "Joliet أو Kane County.",
    },
    "zip_unsupported": {
        "en": "We couldn't use that ZIP code. Send your city or county instead.",
        "es": "No pudimos usar ese código postal. Envíe su ciudad o condado.",
        "fr": "Nous n'avons pas pu utiliser ce code postal. Envoyez votre ville ou comté.",
        "ar": "لم نتمكن من استخدام هذا الرمز البريدي. أرسل مدينتك أو مقاطعتك.",
    },
    "outside": {
        "en": "OpenAid lists services in Cook, DuPage, Kane and Will counties for now.",
        "es": "Por ahora OpenAid muestra servicios en los condados de Cook, DuPage, Kane y Will.",
        "fr": "Pour l'instant, OpenAid couvre les comtés de Cook, DuPage, Kane et Will.",
        "ar": "يغطي OpenAid حاليًا مقاطعات Cook وDuPage وKane وWill فقط.",
    },
    "none": {
        "en": 'No listings matched. Try fewer words, like "food" or "lawyer".',
        "es": 'No encontramos servicios. Pruebe con menos palabras, como "comida" o ' '"abogado".',
        "fr": 'Aucun résultat. Essayez avec moins de mots, comme "nourriture" ou "avocat".',
        "ar": 'لم نجد نتائج. جرّب كلمات أقل، مثل "طعام" أو "محامي".',
    },
    "ambiguous_none": {
        "en": "{place} is in more than one county. Which county are you in? For example "
        '"{need} in {county}".',
        "es": "{place} está en varios condados. ¿En qué condado está? Por ejemplo "
        '"{need} en {county}".',
        "fr": "{place} est dans plusieurs comtés. Dans quel comté êtes-vous ? Par exemple "
        '"{need} à {county}".',
        "ar": '{place} تقع في أكثر من مقاطعة. في أي مقاطعة أنت؟ مثلًا "{need} في {county}".',
    },
    "found": {
        "en": "{total} found for {place}. Top {shown}:",
        "es": "{total} resultados en {place}. Los primeros {shown}:",
        "fr": "{total} résultats pour {place}. Les {shown} premiers :",
        "ar": "{total} نتيجة في {place}. أول {shown}:",
    },
    "ambiguous": {
        "en": "{place} is in more than one county; only services covering all of them are "
        "shown. Add your county to see more.",
        "es": "{place} está en varios condados; solo se muestran servicios que cubren todos. "
        "Agregue su condado para ver más.",
        "fr": "{place} est dans plusieurs comtés ; seuls les services qui les couvrent tous "
        "sont affichés. Ajoutez votre comté pour en voir plus.",
        "ar": "{place} تقع في أكثر من مقاطعة؛ نعرض فقط الخدمات التي تغطيها كلها. أضف مقاطعتك "
        "لرؤية المزيد.",
    },
    "more": {
        "en": "More: {url}",
        "es": "Más: {url}",
        "fr": "Plus : {url}",
        "ar": "المزيد: {url}",
    },
}

HELP_WORDS = frozenset({"help", "info", "menu", "hi", "hello", "ayuda", "hola", "aide", "bonjour"})
ARABIC_HELP_WORDS = frozenset(fold(w) for w in ("مساعدة", "مرحبا", "السلام عليكم"))
_SPANISH_HINTS = frozenset(
    {
        "ayuda",
        "hola",
        "necesito",
        "busco",
        "comida",
        "abogado",
        "renta",
        "medico",
        "en",
        "cerca",
        "para",
        "trabajo",
        "vivienda",
        "desalojo",
        "clases",
        "ingles",
    }
)
_FRENCH_HINTS = frozenset(
    {
        "aide",
        "bonjour",
        "besoin",
        "avocat",
        "nourriture",
        "loyer",
        "logement",
        "emploi",
        "pres",
        "pour",
        "cherche",
        "medecin",
        "cours",
        "anglais",
    }
)
# Words that introduce the place: "food in Aurora", "comida en Joliet", "avocat à Elgin".
# Folded, so "à" and "près" match as "a" and "pres".
_PLACE_MARKERS: tuple[tuple[str, ...], ...] = (
    ("in",),
    ("near",),
    ("around",),
    ("en",),
    ("cerca", "de"),
    ("a",),
    ("pres", "de"),
    ("dans",),
    ("في",),
    ("قرب",),
    ("بالقرب", "من"),
)
_ZIP = re.compile(r"(?<!\d)(\d{5})(?:-\d{4})?(?!\d)")
_WORDS = re.compile(r"[^\W_]+", re.UNICODE)


def detect_locale(body: str) -> Locale:
    if is_arabic(body):
        return "ar"
    words = set(_WORDS.findall(fold(body)))
    es, fr = len(words & _SPANISH_HINTS), len(words & _FRENCH_HINTS)
    if es > fr:
        return "es"
    if fr > es or "à" in body.lower():
        return "fr"
    return "en"


@dataclass(frozen=True)
class ParsedText:
    need: str
    place: str | None


def parse(body: str) -> ParsedText:
    """Split a message into what is needed and where. The place comes last, if anywhere."""
    text = " ".join(body.split()).strip(" ,.?!")
    zip_match = _ZIP.search(text)
    if zip_match:
        words = (text[: zip_match.start()] + " " + text[zip_match.end() :]).split()
        return ParsedText(" ".join(_without_trailing_marker(words)).strip(" ,"), zip_match.group(1))
    words = text.split()
    folded = [fold(w).strip(" ,.?!") for w in words]
    # "need a lawyer in Aurora": try the last marker first, and only accept a place that is
    # known, so the article "a" or a stray "in" never swallows part of the need.
    for i in range(len(words) - 1, 0, -1):
        for marker in _PLACE_MARKERS:
            end = i + len(marker)
            if end < len(words) and tuple(folded[i:end]) == marker:
                place = " ".join(words[end:]).strip(" ,.?!")
                if _resolves(place):
                    return ParsedText(" ".join(words[:i]).strip(" ,"), place)
    # No marker: "lawyer Aurora", "food Kane County", or only a place.
    for size in (3, 2, 1):
        if len(words) >= size and _resolves(" ".join(words[-size:])):
            return ParsedText(" ".join(words[:-size]).strip(" ,"), " ".join(words[-size:]))
    # A marker followed by a place we don't know: report the place rather than guess.
    for i in range(len(words) - 1, 0, -1):
        for marker in _PLACE_MARKERS:
            if marker == ("a",):  # too common a word to read as "at"
                continue
            end = i + len(marker)
            if end < len(words) and tuple(folded[i:end]) == marker:
                return ParsedText(" ".join(words[:i]), " ".join(words[end:]))
    return ParsedText(text, None)


def _without_trailing_marker(words: list[str]) -> list[str]:
    folded = [fold(w).strip(" ,.?!") for w in words]
    for marker in _PLACE_MARKERS:
        if len(words) > len(marker) and tuple(folded[-len(marker) :]) == marker:
            return words[: -len(marker)]
    return words


def _resolves(place: str) -> bool:
    try:
        resolve_area(place)
    except (UnknownArea, ZipNotSupported):
        return False
    return True


def _message(key: str, locale: Locale, **params: object) -> str:
    return MESSAGES[key][locale].format(**params)


def _county(code: str) -> ResolvedArea:
    return ResolvedArea(COUNTY_NAMES[code], (code,), False, code in LAUNCH_COUNTIES, "county")


def _place_label(area: ResolvedArea) -> str:
    return area.query.strip()


def _search(
    session: Session, settings: Settings, need: str, area: ResolvedArea
) -> tuple[int, list[Service], dict[int, float]]:
    """Same order of attempts as the web search: exact, spelling-corrected, then partial.

    Also returns miles to each service's nearest office, known only when the place is a ZIP.
    """
    req = SearchRequest(q=need[:200], area=None, page_size=MAX_RESULTS)
    plan = search_service.SearchPlan(req=req, area=area, datasets=settings.visible_datasets)
    total, services = search_service.search(session, plan)
    if total == 0:
        fixed = search_service.corrected_query(session, plan)
        if fixed:
            retry = search_service.SearchPlan(
                req=req.model_copy(update={"q": fixed}),
                area=area,
                datasets=settings.visible_datasets,
            )
            fixed_total, fixed_services = search_service.search(session, retry)
            if fixed_total:
                plan, total, services = retry, fixed_total, fixed_services
    distances = plan.distances
    if total < search_service.PARTIAL_BELOW and search_service.partial_possible(plan.req.q):
        loose = search_service.SearchPlan(
            req=plan.req, area=area, datasets=settings.visible_datasets, partial=True
        )
        loose_total, loose_services = search_service.search(session, loose)
        if loose_total:
            total, services, distances = loose_total, loose_services, loose.distances
    return total, services, distances


def _site_link(settings: Settings, locale: Locale, path: str, query: dict[str, str]) -> str | None:
    if not settings.public_site_url:
        return None
    base = settings.public_site_url.rstrip("/")
    suffix = f"?{urlencode(query)}" if query else ""
    return f"{base}/{locale}{path}{suffix}"


def _line(index: int, service: Service, miles: float | None, link: str | None) -> str:
    parts = [f"{index}. {service.name}"]
    if service.phone:
        parts.append(service.phone)
    if miles is not None:
        parts.append(f"{miles:g} mi")
    line = " - ".join(parts)
    return f"{line}\n{link}" if link else line


def reply_for(session: Session, settings: Settings, body: str) -> str:
    locale = detect_locale(body)
    words = _WORDS.findall(fold(body))
    if not words or " ".join(words) in HELP_WORDS or " ".join(words) in ARABIC_HELP_WORDS:
        return _message("help", locale)
    parsed = parse(body)
    if not parsed.place:
        return _message("ask_place", locale, need=parsed.need[:40] or "food")
    try:
        area = resolve_area(parsed.place)
    except ZipNotSupported:
        return _message("zip_unsupported", locale)
    except UnknownArea:
        return _message("unknown_place", locale)
    if not area.in_launch_region:
        return _message("outside", locale)
    place = _place_label(area)
    if not _WORDS.findall(parsed.need):
        return _message("ask_need", locale, place=place)
    total, services, distances = _search(session, settings, parsed.need, area)
    if total == 0 and area.ambiguous:
        # Nothing covers every county the city spans; ask which one only if that would help.
        found_in = [
            c for c in area.counties if _search(session, settings, parsed.need, _county(c))[0]
        ]
        if not found_in:
            return _message("none", locale)
        county = COUNTY_NAMES[found_in[0]]
        return _message("ambiguous_none", locale, place=place, need=parsed.need[:40], county=county)
    if total == 0:
        return _message("none", locale)
    lines = [_message("found", locale, total=total, place=place, shown=len(services))]
    for i, service in enumerate(services, start=1):
        lines.append(
            _line(
                i,
                service,
                distances.get(service.id),
                _site_link(settings, locale, f"/resources/{service.slug}", {}),
            )
        )
    if area.ambiguous:
        lines.append(_message("ambiguous", locale, place=place))
    categories = categories_for(_WORDS.findall(fold(parsed.need)))
    query = {"area": parsed.place}
    if categories:
        query["category"] = ",".join(categories)
    more = _site_link(settings, locale, "/resources", query)
    if more and total > len(services):
        lines.append(_message("more", locale, url=more))
    return _fit("\n".join(lines))


def _fit(text: str) -> str:
    if len(text) <= MAX_REPLY_CHARS:
        return text
    return text[: MAX_REPLY_CHARS - 1].rstrip() + "…"


def twilio_signature(auth_token: str, url: str, params: dict[str, str]) -> str:
    """Twilio's request signature: HMAC-SHA1 over the URL plus sorted POST parameters."""
    payload = url + "".join(f"{k}{params[k]}" for k in sorted(params))
    digest = hmac.new(auth_token.encode(), payload.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def _twiml(message: str | None) -> Response:
    inner = f"<Message>{escape(message)}</Message>" if message else ""
    return Response(
        content=f'<?xml version="1.0" encoding="UTF-8"?><Response>{inner}</Response>',
        media_type="application/xml",
    )


def _sender_key(settings: Settings, sender: str) -> str:
    return hashlib.sha256(f"{settings.rate_limit_salt}:text:{sender}".encode()).hexdigest()[:32]


@router.post("/v1/texting/twilio", include_in_schema=False)
async def twilio_webhook(request: Request, session: Session = Depends(get_session)) -> Response:
    settings = get_settings()
    if not settings.texting_enabled:
        return Response(status_code=404)
    # Twilio posts application/x-www-form-urlencoded; parsed here so no multipart package
    # is needed. Twilio never repeats a parameter name.
    raw = (await request.body())[:16384].decode("utf-8", errors="replace")
    params = dict(parse_qsl(raw, keep_blank_values=True))
    expected = twilio_signature(
        settings.twilio_auth_token or "", settings.texting_webhook_url or "", params
    )
    given = request.headers.get("x-twilio-signature", "")
    if not hmac.compare_digest(expected.encode(), given.encode()):
        return Response(status_code=403)
    # Search and the database are synchronous; keep them off the event loop.
    return await run_in_threadpool(_answer, session, settings, params)


def _answer(session: Session, settings: Settings, params: dict[str, str]) -> Response:
    sender = params.get("From", "")
    try:
        ratelimit.check_key(session, "text", _sender_key(settings, sender))
    except ratelimit.RateLimited:
        # Answering every message past the limit would cost money on both sides; stay quiet.
        return _twiml(None)
    body = params.get("Body", "")[:500]
    return _twiml(reply_for(session, settings, body))
