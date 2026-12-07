"""Offline evaluation of directory search against everyday queries (D-035).

    python -m openaid_api.directory_eval data/eval/directory_everyday_v1.json [--split dev]

Runs each query through the real search endpoint (no area or filters) and reports, per split:
- zero_result_rate: queries returning nothing / queries.
- recall_at_10: mean over queries of |relevant ∩ top 10| / |relevant|.
- precision_at_5: mean over queries with results of |relevant ∩ top 5| / min(5, results).
Labels list records that clearly answer the need; an unlabelled result is not necessarily
wrong, so precision is a lower bound.
"""

import argparse
import json
import statistics
from pathlib import Path

from fastapi.testclient import TestClient


def run(client: TestClient, spec: dict, split: str | None) -> dict:
    rows = []
    for q in spec["queries"]:
        if split and q["split"] != split:
            continue
        r = client.post("/v1/resources/search", json={"q": q["q"], "page_size": 10})
        r.raise_for_status()
        got = [item["slug"] for item in r.json()["items"]]
        relevant = set(q["relevant"])
        rows.append(
            {
                "id": q["id"],
                "split": q["split"],
                "q": q["q"],
                "results": len(got),
                "recall": len(relevant & set(got)) / len(relevant),
                "precision": (len(relevant & set(got[:5])) / min(5, len(got))) if got else None,
                "top": got[:5],
            }
        )
    out: dict = {"set": spec["name"], "rows": rows}
    for name in dict.fromkeys(r["split"] for r in rows):
        part = [r for r in rows if r["split"] == name]
        precisions = [r["precision"] for r in part if r["precision"] is not None]
        out[name] = {
            "queries": len(part),
            "zero_result_rate": round(sum(r["results"] == 0 for r in part) / len(part), 3),
            "recall_at_10": round(statistics.mean(r["recall"] for r in part), 3),
            "precision_at_5": round(statistics.mean(precisions), 3) if precisions else None,
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("path", type=Path)
    ap.add_argument("--split")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    from .main import app

    with TestClient(app) as client:
        results = run(client, json.loads(args.path.read_text(encoding="utf-8")), args.split)
    if args.out:
        args.out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", "utf-8")
    for key, value in results.items():
        if isinstance(value, dict):
            print(key, json.dumps(value))
    for r in results["rows"]:
        flag = "  <--" if r["recall"] < 1 else ""
        print(f"  {r['id']} {r['results']:2} recall={r['recall']:.2f} {r['q'][:50]}{flag}")


if __name__ == "__main__":
    main()
