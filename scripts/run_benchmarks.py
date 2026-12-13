"""Run every evaluation set in data/eval/ against the current code and record the results.

    python scripts/run_benchmarks.py postgresql+psycopg://openaid@localhost:5432/openaid_bench

The database must exist and should be used only for this: it is migrated, then the demo
fixture and the real dataset are imported into it. The Ask sets run against the demo fixture
(they were labelled on it), the everyday directory set against the real dataset.

Writes per-query output to data/eval/results/latest/ and a summary to data/eval/RESULTS.md.
Numbers are whatever the code produces today; nothing is adjusted.
"""

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "apps" / "api"
EVAL = ROOT / "data" / "eval"
OUT = EVAL / "results" / "latest"

ASSISTANT_SETS = [
    "assistant_v1",
    "assistant_v2_heldout",
    "assistant_v3_multilingual",
    "assistant_v4_paraphrase_dev",
    "assistant_v4_paraphrase_heldout",
]
DIRECTORY_SETS = ["directory_everyday_v1"]


def run(args: list[str], **env: str) -> None:
    full_env = {**os.environ, **env}
    subprocess.run(
        [sys.executable, *args],
        cwd=API,
        env=full_env,
        check=True,
        stdout=subprocess.DEVNULL,
    )


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    db = sys.argv[1]
    OUT.mkdir(parents=True, exist_ok=True)
    base = {"OPENAID_DATABASE_URL": db, "OPENAID_ASSISTANT_PROVIDER": "extractive"}
    dev = {**base, "OPENAID_MODE": "development"}

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API,
        env={**os.environ, **dev},
        check=True,
    )
    for data in ("data/fixtures/demo.json", "data/real/chicagoland.json"):
        run(["-m", "openaid_api.cli", "import", str(ROOT / data)], **dev)

    demo = {**base, "OPENAID_MODE": "demo", "OPENAID_VISIBLE_DATASETS": "demo"}
    for name in ASSISTANT_SETS:
        out = OUT / f"{name}.json"
        run(
            [
                "-m",
                "openaid_api.cli",
                "eval-assistant",
                str(EVAL / f"{name}.json"),
                "--out",
                str(out),
            ],
            **demo,
        )

    real = {**dev, "OPENAID_VISIBLE_DATASETS": "real"}
    for name in DIRECTORY_SETS:
        out = OUT / f"{name}.json"
        run(
            [
                "-m",
                "openaid_api.directory_eval",
                str(EVAL / f"{name}.json"),
                "--out",
                str(out),
            ],
            **real,
        )

    write_summary()


# Stored runs of the same question sets against a live model (scripts do not call it again).
LIVE_RUNS = {
    "groq-gpt-oss-120b": "live model, before model-written search words (D-033)",
    "groq-gpt-oss-120b-search-words": "live model with model-written search words (D-045)",
    "groq-gpt-oss-120b-eligibility": "plus the rule for questions about qualifying (D-054)",
    "groq-gpt-oss-120b-keep-verified": "plus dropping only unverified sections (D-055)",
    "groq-gpt-oss-120b-who-it-serves": "plus answering from who a service says it serves (D-056)",
    "groq-gpt-oss-120b-modifier-words": "plus not matching on words like \"bill\" alone (D-058)",
}


def live_model_summary() -> list[str]:
    lines = [
        "",
        "## Ask with the live model (stored runs)",
        "",
        "The same question sets answered by the hosted model the live site uses, run once with",
        "`openaid_api.cli eval-assistant` and stored in `data/eval/results/<run>/`. Each run costs",
        "free-tier quota, so this script reads the stored output instead of running them again.",
        "",
        "| Run | Questions | Right outcome | Recall@5 (answerable) | Abstention (unanswerable) |",
        "|---|---|---|---|---|",
    ]
    for run, label in LIVE_RUNS.items():
        folder = EVAL / "results" / run
        if not folder.is_dir():
            continue
        queries = right = recall_hits = recall_n = abstained = abstain_n = 0.0
        for name in ASSISTANT_SETS:
            path = folder / f"{name}.json"
            if not path.exists():
                continue
            res = json.loads(path.read_text(encoding="utf-8"))
            for split in res["splits"]:
                st = res[split]
                queries += st["queries"]
                right += st["outcome_accuracy"] * st["queries"]
                recall_hits += st["recall_at_5"] * st["recall_queries"]
                recall_n += st["recall_queries"]
                abstained += st["abstention_accuracy"] * st["abstention_queries"]
                abstain_n += st["abstention_queries"]
        lines.append(
            f"| `{run}`: {label} | {int(queries)} | {round(right)} of {int(queries)} "
            f"| {recall_hits / recall_n:.3f} | {round(abstained)} of {int(abstain_n)} |"
        )
    return lines


def write_summary() -> None:
    lines = [
        "# Evaluation results",
        "",
        f"Produced by `scripts/run_benchmarks.py` on {date.today().isoformat()}. Per-query output is in",
        "`data/eval/results/latest/`. The query sets were written by hand for this project and have not",
        "been reviewed by an outside person.",
        "",
        "## Ask (retrieval and answers, demo fixture of 24 fictional services)",
        "",
        "Recall@5: share of a question's relevant services that appear in the top 5. Abstention: share",
        "of unanswerable questions that correctly got no answer.",
        "",
        "| Set | Split | Questions | Recall@5 (answerable) | Outcome accuracy | Abstention (unanswerable) |",
        "|---|---|---|---|---|---|",
    ]
    hits = total = 0.0
    held_hits = held_total = 0.0
    for name in ASSISTANT_SETS:
        res = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
        for split in res["splits"]:
            s = res[split]
            lines.append(
                f"| {name} | {split} | {s['queries']} | {s['recall_at_5']:.3f} ({s['recall_queries']}) "
                f"| {s['outcome_accuracy']:.3f} | {s['abstention_accuracy']:.3f} ({s['abstention_queries']}) |"
            )
            hits += s["recall_at_5"] * s["recall_queries"]
            total += s["recall_queries"]
            if "held" in split:
                held_hits += s["recall_at_5"] * s["recall_queries"]
                held_total += s["recall_queries"]
    lines += [
        "",
        f"Recall@5 over all {int(total)} answerable questions: **{hits / total:.3f}**. "
        f"Held-out splits only ({int(held_total)} questions): **{held_hits / held_total:.3f}**.",
        "",
        "The multilingual set was written together with the cross-language vocabulary, so it checks",
        "for regressions rather than measuring generalisation.",
        *live_model_summary(),
        "",
        "## Directory search (real dataset)",
        "",
        "| Set | Split | Queries | Recall@10 | Zero-result rate | Precision@5 (lower bound) |",
        "|---|---|---|---|---|---|",
    ]
    for name in DIRECTORY_SETS:
        res = json.loads((OUT / f"{name}.json").read_text(encoding="utf-8"))
        for split in ("dev", "heldout"):
            s = res[split]
            lines.append(
                f"| {name} | {split} | {s['queries']} | {s['recall_at_10']:.3f} "
                f"| {s['zero_result_rate']:.3f} | {s['precision_at_5']:.3f} |"
            )
    lines += [
        "",
        "Relevance labels were written when the dataset had 27 services, so recall counts only those,",
        "and precision is a lower bound because newer relevant records are unlabelled. The search",
        "vocabulary was extended after the held-out queries were seen (docs/DECISIONS.md D-035).",
        "",
    ]
    (EVAL / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
