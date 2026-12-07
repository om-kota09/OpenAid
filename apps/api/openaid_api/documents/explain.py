"""Rule-based reading of extracted text: literal facts only, never interpretation.

No model is configured, so this module quotes what the document literally says: dates
with their excerpt and page, sentences that state a request, pages that could not be read,
and possible sensitive fields for the owner to review. It never computes a deadline, never
resolves an ambiguous date and never claims that sensitive-field detection is complete.
"""

import re

MONTHS = (
    "january february march april may june july august september october november december "
    "enero febrero marzo abril mayo junio julio agosto septiembre setiembre octubre "
    "noviembre diciembre"
)
_MONTH = "|".join(MONTHS.split())
_DATE_PATTERNS = [
    # March 3, 2026 / 3 March 2026 / 3 de marzo de 2026
    re.compile(rf"\b(?:{_MONTH})\.?\s+\d{{1,2}},?\s+\d{{4}}\b", re.IGNORECASE),
    re.compile(rf"\b\d{{1,2}}\s+(?:de\s+)?(?:{_MONTH})\.?,?\s+(?:de\s+)?\d{{4}}\b", re.IGNORECASE),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(r"\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b"),
]
_NUMERIC = re.compile(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$")

_REQUEST = re.compile(
    r"\b(must|required|requires|you need to|please (?:submit|send|bring|provide|return|call|"
    r"appear|complete|sign)|bring|submit|appear|deadline|no later than|by the date|"
    r"debe|deber[aá]|es necesario|traiga|presente|env[ií]e|fecha l[ií]mite)\b",
    re.IGNORECASE,
)
_SENTENCE = re.compile(r"[^.!?\n]+[.!?]?")

SENSITIVE = {
    "a_number": re.compile(r"\bA[- ]?\d{3}[- ]?\d{3}[- ]?\d{2,3}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "email": re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
    "phone": re.compile(r"(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)"),
    "receipt_number": re.compile(r"\b[A-Z]{3}\d{10}\b"),
}

QUESTIONS = {
    "dates": "Which of these dates, if any, is a deadline for me, and what happens if I miss it?",
    "requests": "What exactly do I need to do or send, and to whom?",
    "unclear": "Some pages could not be read. Can you review the original with me?",
    "always": "Is there anything in this document that I should get legal or medical advice on?",
}

EXCERPT = 160


def mask(text: str) -> str:
    for pattern in SENSITIVE.values():
        text = pattern.sub(lambda m: "•" * min(len(m.group()), 12), text)
    return text


def _excerpt(text: str, start: int, end: int) -> str:
    left = max(0, start - EXCERPT // 2)
    right = min(len(text), end + EXCERPT // 2)
    snippet = " ".join(text[left:right].split())
    return mask(("…" if left else "") + snippet + ("…" if right < len(text) else ""))


def _ambiguous(date_text: str) -> bool:
    """A numeric date whose day and month could be swapped (03/04/2026)."""
    m = _NUMERIC.match(date_text)
    if not m:
        return False
    a, b = int(m.group(1)), int(m.group(2))
    return a != b and a <= 12 and b <= 12


def sensitive_findings(pages: list[dict]) -> list[dict]:
    findings = []
    for page in pages:
        for kind, pattern in SENSITIVE.items():
            count = len(pattern.findall(page["text"]))
            if count:
                findings.append({"type": kind, "page": page["page"], "count": count})
    return findings


def explain(pages: list[dict]) -> dict:
    dates, requests, unclear = [], [], []
    seen_dates: set[tuple[int, str]] = set()
    for page in pages:
        text, number = page["text"], page["page"]
        if page.get("low_text"):
            unclear.append({"page": number, "reason": "little_or_no_text"})
            continue
        for pattern in _DATE_PATTERNS:
            for m in pattern.finditer(text):
                key = (number, m.group())
                if key in seen_dates:
                    continue
                seen_dates.add(key)
                dates.append(
                    {
                        "text": m.group(),
                        "page": number,
                        "excerpt": _excerpt(text, m.start(), m.end()),
                        "ambiguous": _ambiguous(m.group()),
                    }
                )
        for m in _SENTENCE.finditer(text):
            sentence = " ".join(m.group().split())
            if len(sentence) > 12 and _REQUEST.search(sentence):
                requests.append({"page": number, "excerpt": mask(sentence[:300])})
    dates.sort(key=lambda d: (d["page"], d["excerpt"]))
    questions = [QUESTIONS[k] for k, v in (("dates", dates), ("requests", requests)) if v]
    if unclear:
        questions.append(QUESTIONS["unclear"])
    questions.append(QUESTIONS["always"])
    return {
        "method": "local-rules",
        # Literal extraction only. An interpretation needs a configured model provider,
        # consent that names it, and an approved budget; none exist yet.
        "interpretation": None,
        "dates": dates[:40],
        "requests": requests[:40],
        "unclear": unclear,
        "questions": questions,
        "pages": len(pages),
    }
