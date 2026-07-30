"""User profile: a small editable JSON config file, per the project brief
("Use a small editable configuration file or settings page"). Loaded fresh
on every read so hand-edits to data/profile.json take effect immediately."""

import json

import config

DEFAULT_PROFILE = {
    "interests": [
        "learning sciences",
        "human-computer interaction",
        "AI-mediated learning",
        "design ethnography",
        "accessibility",
        "creativity",
    ],
    "adjacent_topics": [
        "cognitive science",
        "media studies",
        "pedagogy",
        "anthropology",
        "cybernetics",
        "design research",
    ],
    "preferred_authors": [],
    "preferred_sources": [],
    "exclusions": [],
    "balance": {
        "relevant": 2,
        "foundational": 1,
        "adjacent": 1,
        "serendipitous": 1,
    },
    "max_items_per_day": 5,
    "ranking_weights": {
        "topic_match": 3.0,
        "preferred_author": 2.0,
        "preferred_source": 1.5,
        "recency": 1.0,
        "exclusion_penalty": -100.0,
    },
    "pdf_open_preference": "new-tab",
}


def load_profile():
    if not config.PROFILE_PATH.exists():
        save_profile(DEFAULT_PROFILE)
        return dict(DEFAULT_PROFILE)
    with open(config.PROFILE_PATH, "r", encoding="utf-8") as f:
        loaded = json.load(f)
    merged = dict(DEFAULT_PROFILE)
    merged.update(loaded)
    return merged


def save_profile(profile):
    config.PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(config.PROFILE_PATH, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, sort_keys=True)
        f.write("\n")


def apply_feedback(profile, feedback):
    """Nudge ranking weights based on 'more/less like this' / 'not relevant'.
    Deliberately simple additive adjustment -- no ML, just a transparent
    weight bump per the brief's "do not build a sophisticated ML system"."""
    weights = profile.setdefault("ranking_weights", dict(DEFAULT_PROFILE["ranking_weights"]))
    step = {
        "more_like_this": 0.25,
        "less_like_this": -0.25,
        "not_relevant": -0.5,
    }.get(feedback, 0)
    if step:
        weights["topic_match"] = round(weights.get("topic_match", 3.0) + step, 3)
    return profile
