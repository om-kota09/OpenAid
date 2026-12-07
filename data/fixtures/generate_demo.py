"""Generates data/fixtures/demo.json: SYNTHETIC demo data.

Every organization, service, phone number, address and URL here is fictional.
Phones use the reserved 555-01xx range and URLs use example.org.
Do not import this file with dataset=real; the importer keeps datasets separate
and production mode refuses to show the demo dataset.
"""

import json
from pathlib import Path

SRC = "https://example.org/demo-source/"

# Office points are synthetic too: each city's office sits near the Census internal point of
# one of its ZIP codes (apps/api/openaid_api/data/il_zip.json), nudged per service so offices
# in the same city do not overlap on the map (D-038).
_ZIPS = json.loads(
    (Path(__file__).resolve().parents[2] / "apps/api/openaid_api/data/il_zip.json").read_text(
        encoding="utf-8"
    )
)["zips"]
CITY_ZIP = {
    "Addison": "60101",
    "Aurora": "60505",
    "Bolingbrook": "60440",
    "Chicago": "60608",
    "Cicero": "60804",
    "Elgin": "60120",
    "Joliet": "60432",
    "Naperville": "60540",
    "Wheaton": "60187",
}


def _point(city, n):
    z = _ZIPS[CITY_ZIP[city]]
    return round(z["lat"] + 0.003 * (n % 5), 5), round(z["lon"] + 0.004 * (n % 3), 5)

orgs = {
    "riverbend": "Riverbend Immigrant Legal Center (demo)",
    "prairie": "Prairie State Legal Line (demo)",
    "lakeshore": "Lakeshore Justice Project (demo)",
    "harbor": "Harbor Citizenship Network (demo)",
    "compass": "Compass Asylum Information Line (demo)",
    "willow": "Willow Valley Legal Services (demo)",
    "northside": "Northside Community Health Navigators (demo)",
    "meadow": "Meadow Health Enrollment Partners (demo)",
    "foxriver": "Fox River Family Clinic (demo)",
    "stonebridge": "Stonebridge Health Access (demo)",
    "beacon": "Beacon Coverage Helpline (demo)",
    "keystone": "Keystone Workforce Center (demo)",
    "cedar": "Cedar Job Readiness Program (demo)",
    "summit": "Summit Career Services (demo)",
    "ironworks": "Ironworks Workforce Alliance (demo)",
    "openpath": "Open Path Resume Lab (demo)",
    "lantern": "Lantern English Classes (demo)",
    "brightwater": "Brightwater Literacy Council (demo)",
    "oakgrove": "Oak Grove Library Conversation Circles (demo)",
    "skyline": "Skyline Online English (demo)",
    "juniper": "Juniper Adult Learning (demo)",
}

S = []


def svc(
    ext,
    org,
    name,
    cats,
    desc,
    *,
    desc_es=None,
    areas=(),
    langs=(),
    modes=(),
    fee="unknown",
    fee_details=None,
    elig=None,
    bring=None,
    phone=None,
    city=None,
    county=None,
    state="published",
    review="source_checked",
    checked="2026-09-02T15:00:00Z",
    synonyms=None,
    excerpt=None,
):
    n = len(S) + 1
    S.append(
        {
            "external_id": f"demo-{ext}",
            "slug": ext,
            "organization": org,
            "name": name,
            "description": desc,
            "description_es": desc_es,
            "categories": list(cats),
            "delivery_modes": list(modes),
            "fee_status": fee,
            "fee_details": fee_details,
            "eligibility": elig,
            "what_to_bring": bring,
            "phone": phone or f"(312) 555-01{n:02d}",
            "url": f"https://example.org/{ext}",
            "synonyms": synonyms,
            "publication_state": state,
            "review_state": review,
            "source_retrieved_at": checked,
            "source_checked_at": checked if review == "source_checked" else None,
            "areas": list(areas),
            "languages": list(langs),
            "locations": [
                {
                    "label": "Main office",
                    "address": f"{100 + n} Example Ave",
                    "city": city,
                    "county_code": county,
                    "hours": None,
                    "latitude": _point(city, n)[0],
                    "longitude": _point(city, n)[1],
                }
            ]
            if city
            else [],
            "sources": [
                {
                    "source": "demo",
                    "excerpt": excerpt or "Synthetic excerpt for demo purposes.",
                    "supports": "description, coverage, languages",
                }
            ],
        }
    )


L, H, E, G = "legal", "health", "employment", "language_learning"

svc(
    "riverbend-immigration-consultations",
    "riverbend",
    "Immigration legal consultations",
    [L],
    "Free consultations with immigration attorneys and accredited representatives about family petitions, "
    "renewals and other immigration questions.",
    desc_es="Consultas gratuitas con abogados de inmigración sobre peticiones familiares, renovaciones y otras preguntas.",
    areas=["IL-kane", "IL-dupage"],
    langs=["en", "es"],
    modes=["in_person", "phone"],
    fee="free",
    elig="Residents of Kane and DuPage counties. Income limits apply according to the source.",
    bring=["Any immigration notices you have received", "A photo ID if you have one"],
    city="Aurora",
    county="IL-kane",
    synonyms="abogado inmigración attorney lawyer immigration",
    excerpt="We offer free consultations to residents of Kane and DuPage counties, in English and Spanish.",
)
svc(
    "prairie-statewide-legal-hotline",
    "prairie",
    "Statewide immigration legal hotline",
    [L],
    "Phone and online help that answers immigration legal questions and refers callers to local "
    "legal services anywhere in Illinois.",
    desc_es="Ayuda por teléfono y en línea para preguntas legales de inmigración en todo Illinois.",
    areas=["IL"],
    langs=["en", "es", "pl"],
    modes=["phone", "online"],
    fee="free",
    synonyms="abogado hotline línea legal immigration",
)
svc(
    "lakeshore-workers-rights-clinic",
    "lakeshore",
    "Workers' rights legal clinic",
    [L, E],
    "Legal advice on unpaid wages, workplace safety and employment discrimination for Cook County workers.",
    areas=["IL-cook"],
    langs=["en", "es"],
    modes=["in_person"],
    fee="free",
    city="Elgin",
    county="IL-kane",
    elig="Serves people who live or work in Cook County. The office is in Elgin.",
    synonyms="wage theft salario trabajo",
)
svc(
    "harbor-citizenship-workshops",
    "harbor",
    "Citizenship application workshops",
    [L],
    "Group workshops that help eligible permanent residents prepare a naturalization application.",
    areas=["IL-dupage"],
    modes=["in_person"],
    city="Wheaton",
    county="IL-dupage",
    synonyms="naturalization ciudadanía N-400",
)
svc(
    "compass-asylum-information",
    "compass",
    "Asylum information line",
    [L],
    "National phone line with general information about the asylum process and how to find legal help.",
    areas=["US"],
    langs=["en", "es", "fr", "ar"],
    modes=["phone"],
    fee="free",
    synonyms="asilo asylum refugee",
)
svc(
    "willow-immigration-services",
    "willow",
    "Immigration legal services",
    [L],
    "Legal representation and advice for immigration matters for Will County residents.",
    areas=["IL-will"],
    langs=["en"],
    modes=["in_person", "phone"],
    fee="fees_vary",
    fee_details="Fees depend on the type of case, according to the source.",
    city="Joliet",
    county="IL-will",
)
svc(
    "willow-closed-program",
    "willow",
    "Former walk-in legal clinic",
    [L],
    "This walk-in clinic has closed and is kept only for plan history.",
    areas=["IL-will"],
    langs=["en"],
    state="archived",
)
svc(
    "harbor-draft-program",
    "harbor",
    "Draft: DACA renewal clinic",
    [L],
    "Unpublished draft record awaiting review.",
    areas=["IL-dupage"],
    state="draft",
    review="unreviewed",
)
svc(
    "northside-health-navigation",
    "northside",
    "Community health navigation",
    [H],
    "Navigators help people find clinics, understand medical bills and apply for health coverage.",
    desc_es="Navegadores ayudan a encontrar clínicas, entender facturas médicas y solicitar cobertura.",
    areas=["IL-cook"],
    langs=["en", "es", "zh"],
    modes=["in_person", "phone"],
    fee="sliding_scale",
    city="Chicago",
    county="IL-cook",
    synonyms="clínica salud seguro médico doctor",
)
svc(
    "meadow-coverage-enrollment",
    "meadow",
    "Health coverage enrollment help",
    [H],
    "Certified assisters help with health insurance applications and renewals.",
    areas=["IL-dupage"],
    langs=["en", "es", "ar"],
    modes=["in_person", "phone"],
    fee="free",
    city="Addison",
    county="IL-dupage",
    synonyms="insurance seguro medicaid enrollment",
)
svc(
    "foxriver-family-clinic",
    "foxriver",
    "Family clinic visits",
    [H],
    "Primary care visits for adults and families, with payment based on income.",
    langs=["es"],
    modes=["in_person"],
    fee="sliding_scale",
    city="Elgin",
    county="IL-kane",
    synonyms="clínica doctor médico",
)
svc(
    "stonebridge-health-access",
    "stonebridge",
    "Health access counseling",
    [H],
    "Counselors explain options for low-cost care and prescriptions.",
    areas=["IL-will"],
    langs=["en", "es"],
    review="needs_recheck",
    checked="2025-10-01T15:00:00Z",
)
svc(
    "beacon-coverage-helpline",
    "beacon",
    "Coverage helpline",
    [H],
    "A statewide phone helpline that answers questions about health coverage options.",
    areas=["IL"],
    langs=["en", "es"],
    modes=["phone"],
    fee="free",
)
svc(
    "keystone-job-readiness",
    "keystone",
    "Job readiness workshops",
    [E],
    "Workshops on resumes, interviews and workplace rights, plus one-on-one job search coaching.",
    areas=["IL-cook"],
    langs=["en", "es", "pl"],
    modes=["in_person", "online"],
    fee="free",
    city="Chicago",
    county="IL-cook",
    synonyms="empleo trabajo job resume",
)
svc(
    "cedar-employment-coaching",
    "cedar",
    "Employment coaching",
    [E],
    "Coaching and referrals to local employers for job seekers.",
    desc_es="Asesoría y referencias a empleadores locales para personas que buscan trabajo.",
    areas=["IL-kane"],
    langs=["es"],
    modes=["in_person"],
    fee="free",
    city="Aurora",
    county="IL-kane",
    synonyms="empleo trabajo",
)
svc(
    "summit-career-services",
    "summit",
    "Career services",
    [E],
    "Career assessments and training program referrals.",
    areas=["IL-dupage"],
    langs=["en"],
    modes=["in_person"],
    fee="fees_vary",
    city="Naperville",
    county="IL-dupage",
)
svc(
    "ironworks-workforce",
    "ironworks",
    "Workforce training referrals",
    [E],
    "Referrals to short-term job training programs.",
    areas=["IL-will"],
    modes=["in_person"],
    fee="free",
    city="Joliet",
    county="IL-will",
)
svc(
    "openpath-resume-lab",
    "openpath",
    "Online resume lab",
    [E],
    "Self-paced online lessons and volunteer feedback on resumes.",
    areas=["US"],
    langs=["en", "es"],
    modes=["online"],
    fee="free",
    synonyms="currículum resume",
)
svc(
    "lantern-english-classes",
    "lantern",
    "English classes for adults",
    [G],
    "Beginner to advanced English classes with evening options.",
    desc_es="Clases de inglés para adultos, de nivel principiante a avanzado, con horarios por la tarde.",
    areas=["IL-cook"],
    langs=["es", "zh"],
    modes=["in_person"],
    fee="free",
    city="Chicago",
    county="IL-cook",
    synonyms="ESL inglés clases English",
)
svc(
    "brightwater-esl",
    "brightwater",
    "ESL and literacy tutoring",
    [G],
    "One-on-one tutoring in English reading and conversation.",
    areas=["IL-kane"],
    langs=["es"],
    modes=["in_person"],
    fee="free",
    city="Aurora",
    county="IL-kane",
    synonyms="ESL inglés tutor",
)
svc(
    "oakgrove-conversation-circles",
    "oakgrove",
    "English conversation circles",
    [G],
    "Weekly informal conversation practice groups.",
    areas=["IL-dupage"],
    modes=["in_person"],
    fee="free",
    city="Wheaton",
    county="IL-dupage",
    synonyms="ESL inglés conversación",
)
svc(
    "skyline-online-english",
    "skyline",
    "Online English courses",
    [G],
    "Structured online English courses with live instructors.",
    areas=["US"],
    langs=["en"],
    modes=["online"],
    fee="paid",
    fee_details="Course fee required, according to the source.",
)
svc(
    "juniper-adult-english",
    "juniper",
    "Adult English and civics classes",
    [G],
    "English classes that also prepare students for the civics part of the citizenship interview.",
    areas=["IL-will"],
    langs=["es", "ar"],
    modes=["in_person"],
    fee="sliding_scale",
    city="Bolingbrook",
    county="IL-will",
    synonyms="ESL inglés civics cívica",
)
svc(
    "riverbend-know-your-rights",
    "riverbend",
    "Know your rights sessions",
    [L],
    "Community sessions explaining rights during encounters with immigration officers.",
    desc_es="Sesiones comunitarias sobre sus derechos ante agentes de inmigración.",
    areas=["IL-cook"],
    langs=["es"],
    modes=["in_person"],
    fee="free",
    city="Cicero",
    county="IL-cook",
    synonyms="derechos rights",
)

payload = {
    "dataset": "demo",
    "label": "SYNTHETIC DEMO DATA. All organizations, services and contact details are fictional.",
    "sources": [
        {
            "key": "demo",
            "url": SRC,
            "publisher": "Synthetic demo source (not a real publisher)",
            "retrieved_at": "2026-09-02T15:00:00Z",
            "usage_notes": "Synthetic, for development only.",
        }
    ],
    "organizations": [
        {"external_id": k, "name": v, "website": f"https://example.org/{k}"}
        for k, v in orgs.items()
    ],
    "services": S,
}
Path(__file__).with_name("demo.json").write_text(
    json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
)
print(f"wrote {len(S)} services")
