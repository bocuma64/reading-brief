"""Orchestrates one end-to-end run: fetch -> dedupe -> rank -> select five
-> resolve OA links -> explain -> estimate reading time -> store.

Each stage is a separate, testable function so the pipeline itself stays a
thin sequence of calls (see generate_brief at the bottom)."""

import datetime as dt

import config
import repo
from . import dedupe as dedupe_mod
from . import explain
from . import ranking
from .reading_time import estimate_reading_minutes
from .sources import DEFAULT_SOURCES
from .sources.unpaywall import resolve_oa_pdf


class BriefAlreadyExists(Exception):
    pass


def fetch_candidates(profile, sources=None, limit_per_query=8, log=None):
    """Queries every source once per interest topic. A source that raises
    is skipped (logged, not fatal) -- one flaky API must not block the
    whole run."""
    sources = sources if sources is not None else DEFAULT_SOURCES
    queries = list(dict.fromkeys(profile.get("interests", []) + profile.get("adjacent_topics", [])))
    all_candidates = []

    for source in sources:
        for query in queries:
            try:
                results = source.fetch(query, limit=limit_per_query)
                all_candidates.extend(results)
            except Exception as exc:  # noqa: BLE001 - deliberately broad, see docstring
                if log:
                    log(f"  [{source.name}] query '{query}' failed: {exc}")
    return all_candidates


def score_and_classify(candidates, profile, current_year):
    scored = []
    for candidate in candidates:
        score, breakdown = ranking.score_candidate(candidate, profile, current_year)
        category = ranking.classify_category(candidate, breakdown, current_year)
        scored.append((candidate, score, breakdown, category))
    return scored


def exclude_recently_shown(scored_candidates, recent_identities):
    """Drops candidates already shown recently, unless they're classified
    foundational (those are allowed to recur -- 'worth revisiting')."""
    kept = []
    for candidate, score, breakdown, category in scored_candidates:
        if category == "foundational":
            kept.append((candidate, score, breakdown, category))
            continue
        fake_identity_list = [
            {"doi": i["doi"], "arxiv_id": i["arxiv_id"], "canonical_url": i["canonical_url"]}
            for i in recent_identities
        ]
        if dedupe_mod.is_duplicate_of_existing(candidate, fake_identity_list):
            continue
        kept.append((candidate, score, breakdown, category))
    return kept


def enrich_and_finalize(selected, log=None):
    """Resolves OA PDFs, estimates reading time, and generates the
    why/summary text for the five selected candidates. Returns a list of
    dicts ready to be persisted."""
    finalized = []
    for candidate, score, breakdown, category in selected:
        candidate = dict(candidate)

        if not candidate.get("pdf_url") and candidate.get("doi"):
            pdf_url, landing_page = resolve_oa_pdf(candidate["doi"])
            if pdf_url:
                candidate["pdf_url"] = pdf_url
            if not candidate.get("publisher_url") and landing_page:
                candidate["publisher_url"] = landing_page

        minutes, basis = estimate_reading_minutes(
            word_count=candidate.get("word_count"),
            page_count=candidate.get("page_count"),
            doc_type=candidate.get("doc_type"),
        )
        candidate["estimated_reading_minutes"] = minutes
        candidate["reading_time_basis"] = basis

        why_text, why_source = explain.generate_why_selected(candidate, breakdown, category)
        summary_text, summary_source = explain.generate_summary(candidate)

        candidate["tags"] = list(dict.fromkeys(
            (breakdown.get("topic_hits") or []) + (breakdown.get("adjacent_hits") or [])
        ))

        finalized.append({
            "candidate": candidate,
            "score": score,
            "breakdown": breakdown,
            "category": category,
            "why_selected": why_text,
            "why_source": why_source,
            "summary": summary_text,
            "summary_source": summary_source,
        })
        if log:
            log(f"  selected [{category}] {candidate.get('title')} (score={score})")
    return finalized


def persist_brief(conn, date_str, finalized_items):
    existing = repo.get_brief_by_date(conn, date_str)
    if existing:
        repo.delete_brief_items(conn, existing["id"])
        brief_id = existing["id"]
    else:
        brief_id = repo.create_brief(conn, date_str)

    for position, item in enumerate(finalized_items, start=1):
        candidate = item["candidate"]
        paper = repo.find_paper_by_identity(
            conn,
            doi=candidate.get("doi"),
            arxiv_id=candidate.get("arxiv_id"),
            canonical_url=candidate.get("canonical_url"),
        )
        if paper is None:
            paper_id = repo.insert_paper(conn, candidate)
        else:
            paper_id = paper["id"]

        repo.add_brief_item(
            conn,
            brief_id=brief_id,
            paper_id=paper_id,
            position=position,
            why_selected=item["why_selected"],
            category=item["category"],
            score=item["score"],
            why_source=item["why_source"],
        )
        if item.get("summary"):
            repo.upsert_paper_state(
                conn,
                paper_id,
                summary=item["summary"],
                summary_source=item["summary_source"],
            )
    return brief_id


def generate_brief(conn, date_str, profile, sources=None, force=False, dry_run=False, log=None):
    """Runs the full pipeline for one date. Raises BriefAlreadyExists if a
    brief for that date is already published and force/dry_run are both
    False -- briefs are stable once published, per the product spec."""
    existing = repo.get_brief_by_date(conn, date_str)
    if existing and not force and not dry_run:
        raise BriefAlreadyExists(date_str)

    current_year = dt.date.fromisoformat(date_str).year
    profile = profile or {}

    candidates = fetch_candidates(profile, sources=sources, log=log)
    candidates = dedupe_mod.dedupe_candidates(candidates)
    scored = score_and_classify(candidates, profile, current_year)

    lookback = (dt.date.fromisoformat(date_str) - dt.timedelta(days=config.RECENT_LOOKBACK_DAYS_FOR_DEDUPE)).isoformat()
    recent_identities = repo.recent_paper_identities(conn, lookback)
    scored = exclude_recently_shown(scored, recent_identities)

    selected = ranking.select_daily_five(scored, profile, seed=date_str)

    if dry_run:
        return {
            "date": date_str,
            "candidate_count": len(candidates),
            "selected": [
                {
                    "title": c.get("title"),
                    "year": c.get("year"),
                    "score": score,
                    "category": category,
                    "breakdown": breakdown,
                }
                for c, score, breakdown, category in selected
            ],
        }

    finalized = enrich_and_finalize(selected, log=log)
    brief_id = persist_brief(conn, date_str, finalized)
    return {"date": date_str, "brief_id": brief_id, "item_count": len(finalized)}
