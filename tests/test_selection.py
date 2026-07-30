import profile as profile_mod
from ingest.ranking import classify_category, score_candidate, select_daily_five


def _candidate(title, year, tags=""):
    return {
        "title": title,
        "authors": "Someone",
        "year": year,
        "abstract": tags,
        "source": "Test Journal",
    }


def test_score_candidate_rewards_topic_match():
    profile = profile_mod.DEFAULT_PROFILE
    on_topic = _candidate("A study of accessibility in HCI", 2024, "accessibility hci")
    off_topic = _candidate("A study of soil chemistry", 2024, "soil chemistry")
    score_on, _ = score_candidate(on_topic, profile, current_year=2026)
    score_off, _ = score_candidate(off_topic, profile, current_year=2026)
    assert score_on > score_off


def test_score_candidate_applies_exclusion_penalty():
    profile = dict(profile_mod.DEFAULT_PROFILE)
    profile["exclusions"] = ["soil chemistry"]
    candidate = _candidate("A study of soil chemistry", 2024, "soil chemistry")
    score, breakdown = score_candidate(candidate, profile, current_year=2026)
    assert score < 0
    assert "excluded_on" in breakdown


def test_classify_category_marks_old_papers_foundational():
    candidate = _candidate("Plans and Situated Actions", 1987, "design ethnography")
    breakdown = {"topic_hits": ["design ethnography"], "adjacent_hits": []}
    category = classify_category(candidate, breakdown, current_year=2026)
    assert category == "foundational"


def test_classify_category_marks_adjacent_when_only_adjacent_topics_match():
    candidate = _candidate("Cognition in the Wild", 2020, "cognitive science")
    breakdown = {"topic_hits": [], "adjacent_hits": ["cognitive science"]}
    category = classify_category(candidate, breakdown, current_year=2026)
    assert category == "adjacent"


def test_select_daily_five_respects_default_balance():
    profile = profile_mod.DEFAULT_PROFILE
    scored = []
    for i in range(3):
        scored.append((_candidate(f"Relevant paper {i}", 2025), 10 - i, {"topic_hits": ["x"], "adjacent_hits": []}, "relevant"))
    for i in range(3):
        scored.append((_candidate(f"Foundational paper {i}", 1990), 5 - i, {"topic_hits": ["x"], "adjacent_hits": []}, "foundational"))
    for i in range(3):
        scored.append((_candidate(f"Adjacent paper {i}", 2020), 4 - i, {"topic_hits": [], "adjacent_hits": ["y"]}, "adjacent"))

    selected = select_daily_five(scored, profile, seed="2026-07-30")

    assert len(selected) == 5
    categories = [entry[3] for entry in selected]
    assert categories.count("relevant") == 2
    assert categories.count("foundational") == 1
    assert categories.count("adjacent") == 1
    assert categories.count("serendipitous") == 1


def test_select_daily_five_never_exceeds_max_items():
    profile = profile_mod.DEFAULT_PROFILE
    scored = [
        (_candidate(f"Paper {i}", 2025), 10 - i, {"topic_hits": ["x"], "adjacent_hits": []}, "relevant")
        for i in range(20)
    ]
    selected = select_daily_five(scored, profile, seed="2026-07-30")
    assert len(selected) == 5


def test_select_daily_five_backfills_when_a_bucket_is_empty():
    profile = profile_mod.DEFAULT_PROFILE
    scored = [
        (_candidate(f"Relevant paper {i}", 2025), 10 - i, {"topic_hits": ["x"], "adjacent_hits": []}, "relevant")
        for i in range(6)
    ]
    selected = select_daily_five(scored, profile, seed="2026-07-30")
    assert len(selected) == 5


def test_select_daily_five_is_deterministic_for_same_seed():
    profile = profile_mod.DEFAULT_PROFILE
    scored = [
        (_candidate(f"Paper {i}", 2025), 1, {"topic_hits": ["x"], "adjacent_hits": []}, "relevant")
        for i in range(10)
    ]
    first = select_daily_five(scored, profile, seed="2026-07-30")
    second = select_daily_five(scored, profile, seed="2026-07-30")
    assert [e[0]["title"] for e in first] == [e[0]["title"] for e in second]
