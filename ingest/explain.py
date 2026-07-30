"""Generates the one-or-two sentence 'why this is here' explanation and an
optional short summary. Uses the LLM only for this generative-writing task
-- exactly the use the brief calls out as appropriate -- and falls back to
a deterministic template when no API key is configured, so the pipeline
never depends on a network LLM call to function.

Summaries generated here are always abstract-derived: the pipeline never
fetches or reads full text, so it must never claim otherwise."""

import config

try:
    import anthropic
except ImportError:  # pragma: no cover - optional dependency
    anthropic = None

CATEGORY_FRAMING = {
    "relevant": "closely matches",
    "foundational": "is a foundational text behind",
    "adjacent": "connects an adjacent field to",
    "serendipitous": "is a deliberate departure worth a look, adjacent to",
}


def _template_why(candidate, breakdown, category):
    hits = breakdown.get("topic_hits") or breakdown.get("adjacent_hits") or []
    framing = CATEGORY_FRAMING.get(category, "relates to")
    if hits:
        topics = ", ".join(hits[:2])
        return f"This {framing} your interest in {topics}."
    return f"Selected as a {category} pick for today's brief."


def _template_summary(candidate):
    abstract = (candidate.get("abstract") or "").strip()
    if not abstract:
        return "", None
    sentences = abstract.split(". ")
    short = ". ".join(sentences[:2]).strip()
    if short and not short.endswith("."):
        short += "."
    return short, "abstract"


def _client():
    if not config.ANTHROPIC_API_KEY or anthropic is None:
        return None
    return anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)


def generate_why_selected(candidate, breakdown, category):
    client = _client()
    if client is None:
        return _template_why(candidate, breakdown, category), "template"

    prompt = (
        "In one or two sentences, explain why this paper was selected for a "
        f"daily academic reading brief as a '{category}' pick. Be concrete and "
        "specific, referencing the paper's actual content, not generic praise.\n\n"
        f"Title: {candidate.get('title')}\n"
        f"Abstract: {(candidate.get('abstract') or '')[:1200]}"
    )
    try:
        message = client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=120,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(
            block.text for block in message.content if getattr(block, "type", None) == "text"
        ).strip()
        if text:
            return text, "llm"
    except Exception:
        pass
    return _template_why(candidate, breakdown, category), "template"


def generate_summary(candidate):
    """Returns (summary_text, summary_source). summary_source is always
    'abstract' or None -- this pipeline never reads full text."""
    client = _client()
    abstract = (candidate.get("abstract") or "").strip()
    if client is None or not abstract:
        return _template_summary(candidate)

    prompt = (
        "Summarize this paper's abstract in one short sentence, plain language, "
        "no hype. Base this only on the abstract below -- do not imply you have "
        "read the full text.\n\n"
        f"Abstract: {abstract[:1200]}"
    )
    try:
        message = client.messages.create(
            model=config.ANTHROPIC_MODEL,
            max_tokens=80,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(
            block.text for block in message.content if getattr(block, "type", None) == "text"
        ).strip()
        if text:
            return text, "abstract"
    except Exception:
        pass
    return _template_summary(candidate)
