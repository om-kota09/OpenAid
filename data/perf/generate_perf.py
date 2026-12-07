"""Deterministic SYNTHETIC load-test dataset (dataset=perf). Never import into a public database.

python data/perf/generate_perf.py 5000 > /tmp/perf.json
"""

import json
import random
import sys

N = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
rng = random.Random(20260929)
CATS = ["legal", "health", "employment", "language_learning"]
AREAS = ["IL-cook", "IL-dupage", "IL-kane", "IL-will", "IL", "US"]
LANGS = ["en", "es", "pl", "zh", "ar", "fr", "ko", "tl"]
MODES = ["in_person", "phone", "online"]
FEES = ["free", "sliding_scale", "fees_vary", "paid", "unknown"]
WORDS = (
    "immigration legal help lawyer clinic health insurance coverage job training resume english "
    "classes citizenship rights wages tutoring enrollment navigation family petitions workshop"
).split()

services = []
for i in range(N):
    desc = " ".join(rng.choice(WORDS) for _ in range(rng.randint(12, 30)))
    services.append(
        {
            "external_id": f"perf-{i}",
            "slug": f"perf-service-{i}",
            "organization": f"org-{i % 800}",
            "name": f"Perf service {i} {rng.choice(WORDS)}",
            "description": desc,
            "categories": rng.sample(CATS, rng.randint(1, 2)),
            "delivery_modes": rng.sample(MODES, rng.randint(0, 3)),
            "fee_status": rng.choice(FEES),
            "publication_state": "published" if rng.random() > 0.05 else "archived",
            "areas": rng.sample(AREAS, rng.randint(0, 3)),
            "languages": rng.sample(LANGS, rng.randint(0, 4)),
            "sources": [{"source": "perf"}],
        }
    )
json.dump(
    {
        "dataset": "perf",
        "sources": [
            {
                "key": "perf",
                "url": "https://example.org/perf",
                "publisher": "Synthetic perf source",
            }
        ],
        "organizations": [
            {"external_id": f"org-{j}", "name": f"Perf org {j}"} for j in range(800)
        ],
        "services": services,
    },
    sys.stdout,
)
