"""Command line entry points.

python -m openaid_api.cli import data/fixtures/demo.json [--dry-run]
python -m openaid_api.cli reindex     # rebuild assistant chunks that are missing or stale
python -m openaid_api.cli document-worker [--once]   # process document jobs
python -m openaid_api.cli document-sweep             # expiry, unfinished deletions, orphans
python -m openaid_api.cli text "food pantry in Aurora"  # the reply a text would get (D-039)
"""

import argparse
import json
import os
import socket
import sys
import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from .assistant.chunks import reindex
from .db import get_engine
from .importer import csv_to_payload, import_payload, load_file
from .models import AdminAuditEvent, AppProfile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="openaid")
    sub = parser.add_subparsers(dest="cmd", required=True)
    imp = sub.add_parser("import", help="import a JSON resource file")
    imp.add_argument("path", type=Path)
    imp.add_argument("--dry-run", action="store_true")
    imp.add_argument("--errors-csv", type=Path, help="write row-level errors here")
    imp.add_argument("--dataset", choices=["real", "demo", "perf"], help="required for CSV files")
    grant = sub.add_parser("grant-role", help="set a profile's role (server-side admin process)")
    grant.add_argument("subject", help="identity-provider subject (user id)")
    grant.add_argument("role", choices=["member", "editor", "admin"])
    grant.add_argument("--operator", required=True, help="who is running this, for the audit log")
    sub.add_parser("reindex", help="rebuild assistant chunks that are missing or out of date")
    ev = sub.add_parser(
        "eval-assistant",
        help="run the assistant evaluation set (live calls if the provider is configured)",
    )
    ev.add_argument("path", type=Path)
    ev.add_argument("--out", type=Path, help="write full results as JSON here")
    ev.add_argument(
        "--pause",
        type=float,
        default=0.0,
        help="seconds between questions (rate-limited providers)",
    )
    worker = sub.add_parser("document-worker", help="process queued document jobs")
    worker.add_argument("--once", action="store_true", help="drain the queue, then exit")
    sub.add_parser("document-sweep", help="expire documents and remove orphaned files")
    txt = sub.add_parser("text", help="print the reply a text message would get, without Twilio")
    txt.add_argument("message")
    args = parser.parse_args(argv)

    if args.cmd in ("document-worker", "document-sweep"):
        from .config import get_settings
        from .documents import jobs
        from .documents.storage import LocalStorage

        settings = get_settings()
        storage = LocalStorage(settings.documents_storage_dir)
        with sessionmaker(bind=get_engine())() as session:
            if args.cmd == "document-sweep":
                print(json.dumps(jobs.sweep(session, storage)))
                return 0
            name = f"{socket.gethostname()}:{os.getpid()}"
            while True:
                worked = jobs.work_once(session, storage, settings, name)
                if not worked:
                    if args.once:
                        return 0
                    time.sleep(2)

    if args.cmd == "text":
        from .config import get_settings
        from .texting import reply_for

        with sessionmaker(bind=get_engine())() as session:
            print(reply_for(session, get_settings(), args.message))
            session.rollback()
        return 0

    if args.cmd == "eval-assistant":
        from .assistant.evaluate import run
        from .assistant.service import AskContext
        from .config import get_settings
        from .main import get_answer_provider

        with sessionmaker(bind=get_engine())() as session:
            results = run(
                lambda locale: AskContext(
                    session, get_engine(), get_settings(), get_answer_provider(), locale=locale
                ),
                args.path,
                pause=args.pause,
            )
            session.rollback()
        if args.out:
            args.out.write_text(
                json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        for split in results["splits"]:
            print(split, json.dumps(results[split]))
        for row in results["rows"]:
            flag = "" if row["outcome_ok"] and row["recall"] in (None, 1.0) else "  <--"
            if row["fallback"]:
                flag += "  (fallback)"
            print(
                f"  {row['id']} {row['split']:8} {row['outcome']:22} recall={row['recall']}{flag}"
            )
        fallbacks = sum(row["fallback"] for row in results["rows"])
        if fallbacks:
            print(
                f"WARNING: the model did not handle {fallbacks} of {len(results['rows'])} "
                "questions (spent budget or provider failure); this run does not measure it."
            )
        return 0

    if args.cmd == "reindex":
        with sessionmaker(bind=get_engine())() as session:
            rebuilt = reindex(session)
            session.commit()
        print(f"reindexed {rebuilt} services")
        return 0

    if args.cmd == "grant-role":
        with sessionmaker(bind=get_engine())() as session:
            profile = session.execute(
                select(AppProfile).where(AppProfile.auth_subject == args.subject)
            ).scalar_one_or_none()
            if profile is None:
                profile = AppProfile(auth_subject=args.subject)
                session.add(profile)
            previous = profile.role
            profile.role = args.role
            session.add(
                AdminAuditEvent(
                    actor=f"cli:{args.operator}",
                    action="profile.role",
                    target_type="profile",
                    target_id=args.subject,
                    detail=json.dumps({"from": previous, "to": args.role}),
                )
            )
            session.commit()
        print(f"{args.subject}: {previous} -> {args.role}")
        return 0

    if args.cmd == "import":
        with sessionmaker(bind=get_engine())() as session:
            if args.path.suffix.lower() == ".csv":
                if not args.dataset:
                    parser.error("--dataset is required for CSV files")
                text = args.path.read_text(encoding="utf-8-sig")
                payload = csv_to_payload(text, args.dataset)
            else:
                payload = load_file(args.path)
            report = import_payload(session, payload, dry_run=args.dry_run)
        print(f"dataset={report.dataset} dry_run={report.dry_run} {report.summary()}")
        for r in report.rows:
            if r.errors:
                print(f"  row {r.row} {r.external_id}: {r.outcome}: {'; '.join(r.errors)}")
        if args.errors_csv:
            args.errors_csv.write_text(report.error_csv(), encoding="utf-8")
        return 1 if any(r.outcome == "invalid" for r in report.rows) else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
