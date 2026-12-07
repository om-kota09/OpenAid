"""Build apps/api/openaid_api/data/il_zip.json from official Census files (D-038).

    python scripts/build_zip_table.py

Sources (U.S. Census Bureau, public domain):
- 2020 ZCTA-to-county relationship file: which counties each ZIP Code Tabulation Area overlaps
  and how much land is in each.
- 2020 Gazetteer ZCTA file: an internal point (latitude/longitude) for each ZCTA, used as the
  ZIP's location for "about N miles" distances.
- 2020 Gazetteer places file: an internal point for each incorporated Illinois city, village
  and town, used the same way when someone types a town name (D-040). Census-designated places
  (unincorporated) are left out: they are not towns people search by, and names can repeat.

A county is listed for a ZIP when it holds at least MIN_SHARE of the ZIP's land area, so a
sliver of a few houses across a county line does not make every nearby ZIP ambiguous. Counties
are listed largest share first. ZCTAs approximate USPS ZIP codes; a few PO-box-only ZIPs have
no ZCTA and stay unknown.
"""

import csv
import io
import json
import re
import urllib.request
import zipfile
from pathlib import Path

REL = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt"
GAZ = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_zcta_national.zip"
PLACES = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2020_Gazetteer/2020_Gaz_place_national.zip"
OUT = Path(__file__).resolve().parents[1] / "apps" / "api" / "openaid_api" / "data" / "il_zip.json"
MIN_SHARE = 0.02
UA = {"User-Agent": "OpenAid-curation/0.1 (build ZIP table)"}


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:  # noqa: S310
        return r.read()


def county_code(name: str) -> str:
    """'DuPage County' -> 'IL-dupage', matching the app's county codes."""
    return "IL-" + re.sub(r"[^a-z]", "", name.lower().removesuffix(" county"))


def gazetteer(url: str) -> list[dict[str, str]]:
    with zipfile.ZipFile(io.BytesIO(get(url))) as z:
        text = z.read(z.namelist()[0]).decode("utf-8")
    return [
        {k.strip(): v.strip() for k, v in row.items()}
        for row in csv.DictReader(io.StringIO(text), delimiter="\t")
    ]


def town_points() -> dict[str, dict[str, float]]:
    """Incorporated Illinois places by lower-case name ("oak park"), with their internal point."""
    towns = {}
    for row in gazetteer(PLACES):
        if row["USPS"] != "IL" or row["FUNCSTAT"] != "A":
            continue
        name = re.sub(r" (city|village|town)$", "", row["NAME"]).lower()
        towns[name] = {
            "lat": round(float(row["INTPTLAT"]), 5),
            "lon": round(float(row["INTPTLONG"]), 5),
        }
    return dict(sorted(towns.items()))


def main() -> None:
    rows = csv.DictReader(io.StringIO(get(REL).decode("utf-8-sig")), delimiter="|")
    land: dict[str, dict[str, int]] = {}
    names: dict[str, str] = {}
    for row in rows:
        zcta, county = row["GEOID_ZCTA5_20"], row["GEOID_COUNTY_20"]
        if not zcta or not county.startswith("17"):  # 17 = Illinois
            continue
        code = county_code(row["NAMELSAD_COUNTY_20"])
        names[code] = row["NAMELSAD_COUNTY_20"]
        land.setdefault(zcta, {})[code] = int(row["AREALAND_PART"] or 0)

    points = {
        row["GEOID"]: (round(float(row["INTPTLAT"]), 5), round(float(row["INTPTLONG"]), 5))
        for row in gazetteer(GAZ)
    }
    towns = town_points()

    table = {}
    for zcta, parts in sorted(land.items()):
        total = sum(parts.values()) or 1
        counties = [
            c for c, a in sorted(parts.items(), key=lambda kv: -kv[1]) if a / total >= MIN_SHARE
        ]
        if not counties or zcta not in points:
            continue
        lat, lon = points[zcta]
        table[zcta] = {"counties": counties, "lat": lat, "lon": lon}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps(
            {
                "source": "U.S. Census Bureau 2020 ZCTA-county relationship file"
                " and 2020 Gazetteer ZCTA and places files (public domain)",
                "min_land_share": MIN_SHARE,
                "county_names": dict(sorted(names.items())),
                "zips": table,
                "towns": towns,
            },
            separators=(",", ":"),
        )
        + "\n",
        encoding="utf-8",
    )
    multi = sum(1 for v in table.values() if len(v["counties"]) > 1)
    print(
        f"{len(table)} Illinois ZIPs ({multi} span several counties), {len(towns)} towns -> {OUT}"
    )


if __name__ == "__main__":
    main()
