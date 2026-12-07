"""Fetch a provider page for manual curation: honours robots.txt, one request at a time.

    python scripts/fetch_source.py URL [URL ...] --out DIR [--links REGEX]

Writes DIR/<host><path>.txt with the page's visible text, preceded by a header recording the
requested URL, final URL, HTTP status and retrieval time (UTC). Nothing is parsed into
records automatically: the text is read and excerpts are copied verbatim.

If the optional `truststore` package is installed, certificates are verified against the
operating system's trust store (some publishers send chains Python's bundle cannot complete).
"""

import argparse
import gzip
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

USER_AGENT = "OpenAid-curation/0.1 (manual source review; low rate)"
DELAY_SECONDS = 3.0
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe"}
BLOCK_TAGS = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section",
              "article", "header", "footer", "td", "th", "dd", "dt", "address"}  # fmt: skip


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.links: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        if tag in SKIP_TAGS:
            self.skip += 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self.skip:
            self.skip -= 1
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def parse(html: str) -> tuple[str, list[str]]:
    p = _Text()
    p.feed(html)
    text = "".join(p.parts)
    lines = [
        re.sub(r"[ \t\r\f\v\u00a0]+", " ", line).strip() for line in text.split("\n")
    ]
    return "\n".join(line for line in lines if line), p.links


_robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def allowed(url: str) -> bool:
    parts = urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    if base not in _robots:
        # Fetched with our own User-Agent: RobotFileParser.read() sends "Python-urllib", which
        # bot protection often answers with 403, and it then treats the whole site as disallowed.
        rp = urllib.robotparser.RobotFileParser(base + "/robots.txt")
        req = urllib.request.Request(
            base + "/robots.txt", headers={"User-Agent": USER_AGENT}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
                rp.parse(resp.read(500_000).decode("utf-8", "replace").splitlines())
            _robots[base] = rp
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                rp.disallow_all = True  # the site refuses us outright: respect that
                _robots[base] = rp
            else:
                _robots[base] = None  # no robots.txt: no rules
        except (urllib.error.URLError, OSError):
            _robots[base] = None  # unreachable robots.txt: treat as no rules
    rp = _robots[base]
    return rp is None or rp.can_fetch(USER_AGENT, url)


def fetch(url: str, out: Path, links: str | None = None) -> None:
    if not allowed(url):
        print(f"robots.txt disallows {url}", file=sys.stderr)
        return
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html",
            "Accept-Encoding": "identity",
        },
    )
    retrieved = (
        datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - http(s) URLs only
            status, final = resp.status, resp.geturl()
            raw = resp.read(3_000_000)
            if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)  # some servers compress even when not asked
            body = raw.decode(resp.headers.get_content_charset() or "utf-8", "replace")
    except urllib.error.HTTPError as e:
        print(f"{e.code} {url}", file=sys.stderr)
        return
    except (urllib.error.URLError, OSError) as e:
        print(f"error {url}: {e}", file=sys.stderr)
        return
    if final != url and not allowed(final):
        print(f"robots.txt disallows {final} (redirected from {url})", file=sys.stderr)
        return
    parts = urlsplit(final)
    name = (
        re.sub(r"[^A-Za-z0-9.-]+", "_", parts.netloc + parts.path).strip("_")[:120]
        or "page"
    )
    path = out / f"{name}.txt"
    header = f"requested: {url}\nfinal: {final}\nstatus: {status}\nretrieved_at: {retrieved}\n---\n"
    text, hrefs = parse(body)
    path.write_text(header + text, encoding="utf-8")
    print(f"{status} {final} -> {path}")
    if links:
        seen = set()
        for href in hrefs:
            absolute = urljoin(final, href).split("#")[0]
            same_site = urlsplit(absolute).netloc.removeprefix(
                "www."
            ) == parts.netloc.removeprefix("www.")
            if same_site and re.search(links, absolute, re.I) and absolute not in seen:
                seen.add(absolute)
                print(f"  link: {absolute}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument(
        "--links", help="print same-site links whose URL matches this regex"
    )
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for i, url in enumerate(args.urls):
        if i:
            time.sleep(DELAY_SECONDS)
        if not url.startswith(("https://", "http://")):
            print(f"skipping non-http URL {url}", file=sys.stderr)
            continue
        fetch(url, args.out, args.links)


if __name__ == "__main__":
    main()
