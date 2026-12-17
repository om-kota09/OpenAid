# Real data: source registry

`chicagoland.json` holds 101 services from 55 organizations and 114 source records, of which 112 are cited by a service (`ehi-about` and `hana-contact` are cited by none; the weekly source check fetches all 114), for Cook, DuPage, Kane and Will counties (some statewide or national).

Services per category (a service can be in more than one): legal 19, health 21, housing 17, benefits 17, English and citizenship classes 16, food 14, domestic violence help 10, jobs 9.

39 of the 101 services state a service area (D-048); the rest are shown only when "include unknown" is ticked.

Every field shown to users is backed by a verbatim excerpt from the provider's own public page (272 excerpts).

## How records were made

- **Retrieval:** `scripts/fetch_source.py`, one request at a time with a 3-second delay and the User-Agent `OpenAid-curation/0.1`. robots.txt is read with that User-Agent and honoured, including after redirects. Pages behind bot protection or with invalid TLS certificates were skipped, never worked around.
- **Parser:** none. Each page's text was read and the record written by hand. There is no automated extraction and no parser version.
- **Excerpts:** copied verbatim. `scripts/check_sources.py` confirms that every excerpt, and every service phone number, appears in the text of a cited source.
- **Missing stays missing:** fees, languages, delivery modes, hours and service areas are filled in only when the page states them. A clinic's office towns are not treated as its service area. Provider languages are listed only when the page names the languages staff use, not the languages of the site or of students.
- **Review state:** `source_checked`. No record has been reviewed by a person (`human_reviewed` can only be set through the editor API).

## Office coordinates (D-038)

`latitude` and `longitude` on office locations come from the U.S. Census Bureau Geocoder (public domain, no key) via `scripts/geocode_locations.py`. A point is kept only when the geocoder returns exactly one match in the same city as the listed address; otherwise the office stays without a point and is listed for a person to check. 40 of 41 offices have a point. Prairie State Legal Services in West Chicago has none: the geocoder matched North Avenue in Chicago instead. Re-run the script after adding or changing an address.

Coordinates place offices on the map and give "about N miles" distances. They never decide coverage: only a service's listed areas do.

## Access terms

Only publicly posted service information was used: names, eligibility, fees, contacts, addresses and hours. Each record carries attribution through its source URL and publisher. No provider's terms of use were reviewed for reuse restrictions. Review them before any public launch, and remove a provider that objects.

## Update schedule

A GitHub Actions job (`.github/workflows/sources.yml`, D-050) runs the live check every Monday and fails when an excerpt or phone number no longer appears on its page; pages it cannot reach are listed but do not fail it. Re-quote any listing it flags, and re-check by hand whenever a correction report arrives for a record:

```bash
python scripts/check_sources.py data/real/chicagoland.json            # live check, prints any drift
python scripts/check_sources.py data/real/chicagoland.json --stamp    # after fixing, record new dates
python -m openaid_api.cli import data/real/chicagoland.json           # from apps/api
```

A page that can no longer be reached is reported for investigation, not deleted.

## Sources

The full list of publishers and pages is the `sources` array in `chicagoland.json` (publisher and URL for each key). The first 27 records are described here; later additions (D-036) follow the same method.

| Publisher | Pages used | Notes |
|---|---|---|
| National Immigrant Justice Center | legal services for applicants, asylum seekers, contact | |
| Legal Aid Chicago | home, eligibility, how to apply | Eligibility is limited by Legal Services Corporation rules; recorded as stated |
| Prairie State Legal Services | home, how to get started, offices | Two records, one per office, because each office covers different counties |
| Catholic Charities of the Archdiocese of Chicago | immigrant family services | |
| Illinois Coalition for Immigrant and Refugee Rights | programs and services | Hotline number comes from NIJC's contact page |
| Erie Neighborhood House | adult education and training | No street address on the page, so no location |
| Centro de Información | programs and services, contact | The Elgin main office has no street address on the page, so only Carpentersville is listed |
| Cook County Health | CareLink | Left out the dated July 2025–June 2026 HBIA presumptive-eligibility sentence |
| DuPage Health Coalition | Access DuPage | |
| VNA Health Care | benefits assistance | The location list is rendered by script, so no addresses |
| Greater Family Health | home | The location list is rendered by script, so no addresses |
| Erie Family Health Centers | home, locations | |
| Upwardly Global | job seeker resources | National (`US`) |
| workNet DuPage Career Center | job seekers, get started | |
| City Colleges of Chicago | ESL | |
| College of DuPage | adult education | |
| Ladder Up | tax assistance, locations | Added 2026-12-09. Walk-in sites and hours change each tax season, so hours are not recorded |
| Elgin Community College | for the media | Added 2026-12-09 as the source for Kane County coverage of its ESL and citizenship classes ("most of Kane County") |
| Elgin Community College | adult education, ESL | |
| Joliet Junior College | ESL and citizenship | |
| Literacy DuPage | learn English | |

## Skipped and why

| Site | Reason |
|---|---|
| waubonsee.edu | Bot protection (Incapsula) returns 403 |
| chicookworks.org | TLS certificate does not match the host name |
| hiaschicago.org | TLS handshake fails |
| willcountyhealth.org | Sends brotli-compressed bodies even when asked for none |
| jvschicago.org (employment) | Page is clearly stale (raw HTML visible in the text) |
| World Relief Chicagoland | The pages reached are written for donors; no client-facing service facts |
| lcbh.org (Lawyers' Committee for Better Housing) | Cloudflare bot challenge |
| familyshelterservice.org, latinosprogresando.org | Connection timed out |
| literacyworks.org | TLS certificate does not match the host name |
| crisiscenter.org (Elgin) | Refuses our User-Agent (403 on robots.txt) |
| auroralibrary.org | Now redirects to Aurora, Colorado; not the Illinois library |
| lazarushouse.org | A Lazarus House in Lawrence, Massachusetts, not St. Charles, Illinois |
| Kane County Health immigrant page, Chicago Public Library learning page, Joliet Public Library ESL page | Lists of links, not a service |
| Catholic Charities Joliet mobile pantries, Greater Chicago Food Depository LIHEAP page | Schedules or application dates already past: the pages are stale |
| Catholic Charities Chicago emergency financial assistance | Only for people already in its programs |
| Northern Illinois Food Bank child nutrition | For organizations, not individuals |
| Instituto del Progreso Latino, Illinois Legal Aid Online, Aunt Martha's, Food for Greater Elgin | Service details are loaded by script or not on the page |

Location county codes are left empty for cities that span several counties (Chicago, Aurora, Joliet, Naperville), using the app's own place table, because an address alone does not say which county it is in.
