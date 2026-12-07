"""Add coordinates to office locations in a dataset, using the Census Geocoder (D-038).

    python scripts/geocode_locations.py data/real/chicagoland.json

For each location without coordinates, asks the U.S. Census Bureau's public geocoder (no key,
public domain results) for "<address>, <city>, IL". Coordinates are recorded only when the
geocoder returns exactly one match in the same city; anything else is listed for a person to
check, never guessed. One request per second.
"""

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
UA = {"User-Agent": "OpenAid-curation/0.1 (geocode office addresses)"}


def geocode(address: str, city: str) -> tuple[float, float] | str:
    query = urllib.parse.urlencode(
        {"address": address, "benchmark": "Public_AR_Current", "format": "json"}
    )
    req = urllib.request.Request(f"{URL}?{query}", headers=UA)  # noqa: S310 - fixed https host
    with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310 - fixed https host
        matches = json.load(r)["result"]["addressMatches"]
    if len(matches) != 1:
        return f"{len(matches)} matches"
    # One match is not enough: the geocoder can match the right street in the wrong town
    # ("31W001 East North Avenue, West Chicago" matched North Avenue in Chicago).
    matched_city = matches[0].get("addressComponents", {}).get("city", "")
    if matched_city.strip().lower() != city.strip().lower():
        return f"matched a different city ({matched_city.title() or 'none'})"
    c = matches[0]["coordinates"]
    return round(c["y"], 5), round(c["x"], 5)


def main() -> None:
    path = Path(sys.argv[1])
    data = json.loads(path.read_text(encoding="utf-8"))
    done, unmatched = 0, []
    for svc in data["services"]:
        for loc in svc.get("locations") or []:
            if loc.get("latitude") is not None:
                continue
            address = f"{loc['address']}, {loc['city']}, IL"
            result = geocode(address, loc["city"])
            time.sleep(1)
            if isinstance(result, str):
                unmatched.append((svc["slug"], address, result))
                continue
            loc["latitude"], loc["longitude"] = result
            done += 1
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"geocoded {done} locations; {len(unmatched)} not matched:")
    for slug, address, why in unmatched:
        print(f"  {slug}: {address} ({why})")


if __name__ == "__main__":
    main()
