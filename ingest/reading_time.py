"""Deterministic reading-time estimation. No LLM involved -- this is exactly
the kind of thing the brief says should stay rule-based."""

WORDS_PER_MINUTE = 230
MINUTES_PER_PAGE = 2

DOC_TYPE_DEFAULT_MINUTES = {
    "journal-article": 25,
    "conference-paper": 18,
    "preprint": 25,
    "book": 30,  # reading-time proxy for a representative chapter/excerpt
    "book-chapter": 22,
    "report": 35,
    "other": 20,
}


def estimate_reading_minutes(word_count=None, page_count=None, doc_type=None):
    """Returns (minutes, basis). Prefers word_count, then page_count, then
    a doc-type default. Always returns a plausible int >= 1."""
    if word_count:
        minutes = max(1, round(word_count / WORDS_PER_MINUTE))
        return minutes, "word_count"
    if page_count:
        minutes = max(1, round(page_count * MINUTES_PER_PAGE))
        return minutes, "page_count"
    default = DOC_TYPE_DEFAULT_MINUTES.get(doc_type or "other", DOC_TYPE_DEFAULT_MINUTES["other"])
    return default, "doc_type_default"
