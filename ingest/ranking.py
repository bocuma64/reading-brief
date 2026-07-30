"""Transparent weighted scoring, per the brief's explicit instruction to
prefer a simple, inspectable formula over an opaque recommender. Every
score is a sum of named, logged contributions -- `score_candidate` returns
both the total and the breakdown so `--dry-run` can print it."""

import random

FOUNDATIONAL_AGE_YEARS = 15
RECENT_YEARS_FOR_RELEVANT = 4


def _matches_any(text, phrases):
    if not text:
        return []
    lowered = text.lower()
    return [p for p in phrases if p.lower() in lowered]


def score_candidate(candidate, profile, current_year):
    weights = profile["ranking_weights"]
    searchable = " ".join(
        filter(None, [candidate.get("title"), candidate.get("abstract")])
    )

    exclusions_hit = _matches_any(searchable, profile.get("exclusions", []))
    if exclusions_hit:
        return weights["exclusion_penalty"], {"excluded_on": exclusions_hit}

    breakdown = {}
    topic_hits = _matches_any(searchable, profile.get("interests", []))
    breakdown["topic_match"] = len(topic_hits) * weights["topic_match"]

    adjacent_hits = _matches_any(searchable, profile.get("adjacent_topics", []))
    breakdown["adjacent_match"] = len(adjacent_hits) * (weights["topic_match"] * 0.5)

    author_hits = _matches_any(candidate.get("authors") or "", profile.get("preferred_authors", []))
    breakdown["preferred_author"] = len(author_hits) * weights["preferred_author"]

    source_hits = _matches_any(candidate.get("source") or "", profile.get("preferred_sources", []))
    breakdown["preferred_source"] = len(source_hits) * weights["preferred_source"]

    year = candidate.get("year")
    if year and current_year:
        age = max(0, current_year - year)
        breakdown["recency"] = max(0.0, (RECENT_YEARS_FOR_RELEVANT - age)) * weights["recency"]
    else:
        breakdown["recency"] = 0.0

    total = round(sum(breakdown.values()), 3)
    breakdown["topic_hits"] = topic_hits
    breakdown["adjacent_hits"] = adjacent_hits
    return total, breakdown


def classify_category(candidate, breakdown, current_year):
    year = candidate.get("year")
    is_old = bool(year and current_year and (current_year - year) >= FOUNDATIONAL_AGE_YEARS)
    has_topic = bool(breakdown.get("topic_hits"))
    has_adjacent = bool(breakdown.get("adjacent_hits"))

    if is_old:
        return "foundational"
    if has_adjacent and not has_topic:
        return "adjacent"
    return "relevant"


def select_daily_five(scored_candidates, profile, seed):
    """scored_candidates: list of (candidate, score, breakdown, category).
    Picks according to profile['balance'] (default 2 relevant / 1
    foundational / 1 adjacent / 1 serendipitous). Falls back to next-best
    relevant candidates if a bucket is empty, so a thin day still yields
    five items. `seed` makes the serendipitous pick reproducible for a
    given date rather than truly random."""
    balance = profile.get("balance", {"relevant": 2, "foundational": 1, "adjacent": 1, "serendipitous": 1})
    max_items = profile.get("max_items_per_day", 5)

    by_category = {"relevant": [], "foundational": [], "adjacent": []}
    for entry in sorted(scored_candidates, key=lambda e: e[1], reverse=True):
        candidate, score, breakdown, category = entry
        if score <= 0:
            continue
        by_category.setdefault(category, []).append(entry)

    selected = []
    used_ids = set()

    def candidate_key(c):
        return c.get("doi") or c.get("arxiv_id") or c.get("canonical_url") or c.get("title")

    def take(category, count):
        pool = by_category.get(category, [])
        taken = 0
        for entry in pool:
            if taken >= count:
                break
            key = candidate_key(entry[0])
            if key in used_ids:
                continue
            selected.append((entry[0], entry[1], entry[2], category))
            used_ids.add(key)
            taken += 1
        return taken

    take("relevant", balance.get("relevant", 2))
    take("foundational", balance.get("foundational", 1))
    take("adjacent", balance.get("adjacent", 1))

    serendipity_count = balance.get("serendipitous", 1)
    if serendipity_count > 0:
        remaining_pool = [
            entry for entry in scored_candidates
            if candidate_key(entry[0]) not in used_ids and entry[1] > 0
        ]
        rng = random.Random(seed)
        rng.shuffle(remaining_pool)
        taken = 0
        for entry in remaining_pool:
            if taken >= serendipity_count:
                break
            key = candidate_key(entry[0])
            selected.append((entry[0], entry[1], entry[2], "serendipitous"))
            used_ids.add(key)
            taken += 1

    # Backfill from the highest-scoring leftovers if buckets came up short.
    if len(selected) < max_items:
        leftovers = [
            entry for entry in sorted(scored_candidates, key=lambda e: e[1], reverse=True)
            if candidate_key(entry[0]) not in used_ids and entry[1] > 0
        ]
        for candidate, score, breakdown, category in leftovers:
            if len(selected) >= max_items:
                break
            selected.append((candidate, score, breakdown, category))
            used_ids.add(candidate_key(candidate))

    return selected[:max_items]
