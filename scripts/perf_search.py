"""Measures /v1/resources/search latency against a running API that serves the perf dataset.

    python scripts/perf_search.py http://localhost:8001 --requests 600 --concurrency 10
Reports p50/p95/p99 and error rate. Numbers describe the machine it runs on, not production.
"""

import argparse
import asyncio
import random
import statistics
import time

import httpx

QUERIES = [
    {},
    {"categories": ["legal"]},
    {"categories": ["legal"], "area": "IL-kane", "languages": ["es"]},
    {"area": "Aurora", "categories": ["health"]},
    {"q": "immigration lawyer", "area": "IL-cook"},
    {"q": "english classes", "languages": ["zh", "es"], "modes": ["online"]},
    {"fees": ["free"], "include_unknown": True, "area": "IL-will"},
    {"q": "resume training", "page": 3},
    {
        "categories": ["employment"],
        "area": "IL-dupage",
        "languages": ["ar"],
        "modes": ["phone"],
    },
]


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--requests", type=int, default=600)
    ap.add_argument("--concurrency", type=int, default=10)
    args = ap.parse_args()
    rng = random.Random(1)
    lat: list[float] = []
    errors = 0
    sem = asyncio.Semaphore(args.concurrency)
    async with httpx.AsyncClient(base_url=args.base, timeout=30) as client:

        async def one() -> None:
            nonlocal errors
            body = rng.choice(QUERIES)
            async with sem:
                t0 = time.perf_counter()
                r = await client.post("/v1/resources/search", json=body)
                lat.append((time.perf_counter() - t0) * 1000)
                if r.status_code != 200:
                    errors += 1

        t0 = time.perf_counter()
        await asyncio.gather(*(one() for _ in range(args.requests)))
        wall = time.perf_counter() - t0
    q = statistics.quantiles(lat, n=100)
    print(
        f"requests={len(lat)} concurrency={args.concurrency} errors={errors} "
        f"p50={q[49]:.1f}ms p95={q[94]:.1f}ms p99={q[98]:.1f}ms max={max(lat):.1f}ms "
        f"throughput={len(lat) / wall:.0f}/s"
    )


asyncio.run(main())
