#!/usr/bin/env python
"""Command-line entry points for the Academic Reading Brief.

Usage:
    python manage.py seed
    python manage.py generate-brief --date 2026-07-30
    python manage.py generate-brief --date 2026-07-30 --dry-run
    python manage.py generate-brief --date 2026-07-30 --force
"""

import argparse
import datetime as dt
import json
import sys

import config
import db
import profile as profile_mod
import repo
from ingest.pipeline import BriefAlreadyExists, generate_brief


def cmd_seed(args):
    conn = db.get_connection()
    db.init_db(conn)
    profile_mod.load_profile()  # creates data/profile.json with defaults if missing

    with open(config.SEED_PAPERS_PATH, "r", encoding="utf-8") as f:
        seed_papers = json.load(f)

    paper_ids = {}
    for entry in seed_papers:
        existing = None
        if entry.get("doi") or entry.get("arxiv_id") or entry.get("canonical_url"):
            existing = repo.find_paper_by_identity(
                conn, doi=entry.get("doi"), arxiv_id=entry.get("arxiv_id"),
                canonical_url=entry.get("canonical_url"),
            )
        if existing is None:
            row = conn.execute("SELECT id FROM paper WHERE title = ?", (entry["title"],)).fetchone()
            existing = dict(row) if row else None

        if existing:
            paper_ids[entry["key"]] = existing["id"]
            continue

        from ingest.reading_time import estimate_reading_minutes
        minutes, basis = estimate_reading_minutes(
            page_count=entry.get("page_count"), doc_type=entry.get("doc_type")
        )

        paper_id = repo.insert_paper(conn, {
            "title": entry["title"],
            "authors": entry["authors"],
            "year": entry["year"],
            "source": entry["source"],
            "doi": entry.get("doi"),
            "arxiv_id": entry.get("arxiv_id"),
            "canonical_url": entry.get("canonical_url"),
            "abstract_url": entry.get("abstract_url"),
            "pdf_url": entry.get("pdf_url"),
            "publisher_url": entry.get("publisher_url"),
            "abstract": entry.get("abstract"),
            "tags": entry.get("tags", []),
            "estimated_reading_minutes": minutes,
            "reading_time_basis": basis,
            "doc_type": entry.get("doc_type"),
        })
        paper_ids[entry["key"]] = paper_id

    today = dt.date.today()
    seeded_dates = [today - dt.timedelta(days=2), today - dt.timedelta(days=1), today]

    for seed_date in seeded_dates:
        date_str = seed_date.isoformat()
        existing_brief = repo.get_brief_by_date(conn, date_str)
        if existing_brief:
            continue
        brief_id = repo.create_brief(conn, date_str)
        for position, entry in enumerate(seed_papers, start=1):
            repo.add_brief_item(
                conn,
                brief_id=brief_id,
                paper_id=paper_ids[entry["key"]],
                position=position,
                why_selected=entry["why_selected"],
                category=entry["category"],
                score=None,
                why_source="template",
            )

    conn.close()
    print(f"Seeded {len(seed_papers)} papers and {len(seeded_dates)} daily briefs "
          f"({', '.join(d.isoformat() for d in seeded_dates)}).")


def cmd_generate_brief(args):
    conn = db.get_connection()
    db.init_db(conn)
    profile = profile_mod.load_profile()

    date_str = args.date or dt.date.today().isoformat()

    def log(msg):
        print(msg)

    try:
        result = generate_brief(
            conn, date_str, profile,
            force=args.force, dry_run=args.dry_run, log=log,
        )
    except BriefAlreadyExists:
        print(
            f"A brief for {date_str} already exists and briefs are stable once "
            f"published. Re-run with --force to regenerate, or --dry-run to preview."
        )
        sys.exit(1)
    finally:
        conn.close()

    if args.dry_run:
        print(f"\nDry run for {date_str} -- {result['candidate_count']} candidates considered, "
              f"nothing written.\n")
        for item in result["selected"]:
            print(f"  [{item['category']:>13}] score={item['score']:>6}  {item['title']} ({item['year']})")
    else:
        print(f"Generated brief for {date_str}: {result['item_count']} items (brief_id={result['brief_id']}).")


def main():
    parser = argparse.ArgumentParser(description="Academic Reading Brief management commands")
    subparsers = parser.add_subparsers(dest="command", required=True)

    seed_parser = subparsers.add_parser("seed", help="Load seed papers and a few days of sample briefs")
    seed_parser.set_defaults(func=cmd_seed)

    brief_parser = subparsers.add_parser("generate-brief", help="Run the ingestion pipeline for one date")
    brief_parser.add_argument("--date", help="YYYY-MM-DD, defaults to today")
    brief_parser.add_argument("--force", action="store_true", help="Regenerate even if a brief already exists")
    brief_parser.add_argument("--dry-run", action="store_true", help="Show candidate scores, write nothing")
    brief_parser.set_defaults(func=cmd_generate_brief)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
