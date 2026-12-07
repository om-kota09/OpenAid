"""Check that every excerpt in a dataset still appears on its source page.

    python scripts/check_sources.py data/real/chicagoland.json [--snapshots DIR] [--stamp]

Without --snapshots each source URL is fetched live (robots.txt honoured, see fetch_source.py).
With --snapshots, pages saved earlier by fetch_source.py are used instead. Every excerpt and
every service phone number must appear in the text of one of the service's cited sources
(whitespace and quote styles are normalised). --stamp writes each source's retrieval time and
each service's source_retrieved_at / source_checked_at back into the dataset.

A page that cannot be fetched is reported for investigation; nothing is deleted.
Exit status is 1 when any excerpt or phone number is missing.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import fetch_source  # noqa: E402

QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.translate(QUOTES).replace("​", "")).strip().lower()


def digits(text: str) -> str:
    return re.sub(r"\D", "", text)


PHONE = re.compile(r"\(?\b\d{3}\)?[\s.\-]*\d{3}[\s.\-]*\d{4}\b")


def phones_in(text: str) -> set[str]:
    """Ten-digit numbers written as phone numbers (digits from separate numbers never merge)."""
    return {digits(m.group()) for m in PHONE.finditer(text)}


def load_snapshots(folder: Path) -> dict[str, tuple[str, str]]:
    """final URL -> (retrieved_at, text)."""
    out: dict[str, tuple[str, str]] = {}
    for path in folder.glob("*.txt"):
        head, _, body = path.read_text(encoding="utf-8").partition("\n---\n")
        meta = dict(line.split(": ", 1) for line in head.splitlines() if ": " in line)
        for key in ("requested", "final"):
            if key in meta:
                out[meta[key].rstrip("/")] = (meta["retrieved_at"], body)
    return out


def fetch_live(url: str) -> tuple[str, str] | None:
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        fetch_source.fetch(url, Path(tmp))
        snaps = load_snapshots(Path(tmp))
    return snaps.get(url.rstrip("/")) or next(iter(snaps.values()), None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path)
    ap.add_argument("--snapshots", type=Path)
    ap.add_argument("--stamp", action="store_true")
    args = ap.parse_args()
    data = json.loads(args.dataset.read_text(encoding="utf-8"))
    snaps = load_snapshots(args.snapshots) if args.snapshots else {}

    pages: dict[str, tuple[str, str] | None] = {}
    for i, src in enumerate(data["sources"]):
        url = src["url"].rstrip("/")
        if args.snapshots:
            pages[src["key"]] = snaps.get(url)
        else:
            if i:
                fetch_source.time.sleep(fetch_source.DELAY_SECONDS)
            pages[src["key"]] = fetch_live(src["url"])
        if pages[src["key"]] is None:
            print(f"UNREACHABLE {src['key']}: {src['url']} (investigate; not removed)")
        elif args.stamp:
            src["retrieved_at"] = pages[src["key"]][0]

    problems = 0
    for svc in data["services"]:
        cited = {s["source"] for s in svc["sources"]}
        texts = [norm(pages[k][1]) for k in cited if pages.get(k)]
        for s in svc["sources"]:
            page = pages.get(s["source"])
            if page and s.get("excerpt") and norm(s["excerpt"]) not in norm(page[1]):
                problems += 1
                print(
                    f"MISSING excerpt in {svc['external_id']} [{s['source']}]: {s['excerpt'][:80]}"
                )
        phone = svc.get("phone")
        if (
            phone
            and texts
            and not any(digits(phone)[:10] in phones_in(t) for t in texts)
        ):
            if not any(norm(phone) in t for t in texts):  # e.g. "(773) COLLEGE"
                problems += 1
                print(f"MISSING phone in {svc['external_id']}: {phone}")
        if args.stamp:
            times = sorted(pages[k][0] for k in cited if pages.get(k))
            if times:
                svc["source_retrieved_at"] = times[0]
                svc["source_checked_at"] = times[-1]

    if args.stamp:
        args.dataset.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    total = sum(len(s["sources"]) for s in data["services"])
    print(f"{len(data['services'])} services, {total} excerpts, {problems} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
