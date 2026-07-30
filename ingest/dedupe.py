"""Deterministic duplicate detection. No LLM, no fuzzy ML -- just
identifier matching plus a title-similarity threshold, per the brief's
instruction to keep this handled deterministically."""

import re
from difflib import SequenceMatcher

TITLE_SIMILARITY_THRESHOLD = 0.92


def _normalize_title(title):
    if not title:
        return ""
    lowered = title.lower()
    stripped = re.sub(r"[^a-z0-9\s]", "", lowered)
    return re.sub(r"\s+", " ", stripped).strip()


def _titles_similar(a, b):
    if not a or not b:
        return False
    return SequenceMatcher(None, a, b).ratio() >= TITLE_SIMILARITY_THRESHOLD


def dedupe_candidates(candidates):
    """Merges duplicates across sources, preferring the earliest-seen
    candidate but filling in any missing fields (pdf_url, abstract, etc.)
    from later duplicates. Returns a deduped list, order preserved."""
    kept = []
    seen_doi = {}
    seen_arxiv = {}
    seen_canonical_url = {}
    normalized_titles = []  # list of (normalized_title, index_in_kept)

    for candidate in candidates:
        norm_title = _normalize_title(candidate.get("title"))
        match_index = None

        if candidate.get("doi") and candidate["doi"] in seen_doi:
            match_index = seen_doi[candidate["doi"]]
        elif candidate.get("arxiv_id") and candidate["arxiv_id"] in seen_arxiv:
            match_index = seen_arxiv[candidate["arxiv_id"]]
        elif candidate.get("canonical_url") and candidate["canonical_url"] in seen_canonical_url:
            match_index = seen_canonical_url[candidate["canonical_url"]]
        else:
            for existing_title, idx in normalized_titles:
                if _titles_similar(norm_title, existing_title):
                    match_index = idx
                    break

        if match_index is None:
            kept.append(dict(candidate))
            idx = len(kept) - 1
            if candidate.get("doi"):
                seen_doi[candidate["doi"]] = idx
            if candidate.get("arxiv_id"):
                seen_arxiv[candidate["arxiv_id"]] = idx
            if candidate.get("canonical_url"):
                seen_canonical_url[candidate["canonical_url"]] = idx
            if norm_title:
                normalized_titles.append((norm_title, idx))
        else:
            existing = kept[match_index]
            for field, value in candidate.items():
                if not existing.get(field) and value:
                    existing[field] = value
            if candidate.get("doi"):
                seen_doi.setdefault(candidate["doi"], match_index)
            if candidate.get("arxiv_id"):
                seen_arxiv.setdefault(candidate["arxiv_id"], match_index)
            if candidate.get("canonical_url"):
                seen_canonical_url.setdefault(candidate["canonical_url"], match_index)

    return kept


def is_duplicate_of_existing(candidate, existing_identities):
    """Checks a single candidate against already-stored/already-shown
    identities (list of dicts with doi/arxiv_id/canonical_url/title)."""
    norm_title = _normalize_title(candidate.get("title"))
    for identity in existing_identities:
        if candidate.get("doi") and candidate.get("doi") == identity.get("doi"):
            return True
        if candidate.get("arxiv_id") and candidate.get("arxiv_id") == identity.get("arxiv_id"):
            return True
        if candidate.get("canonical_url") and candidate.get("canonical_url") == identity.get("canonical_url"):
            return True
        if identity.get("title") and _titles_similar(norm_title, _normalize_title(identity.get("title"))):
            return True
    return False
