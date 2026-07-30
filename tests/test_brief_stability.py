import profile as profile_mod
import repo
from ingest.pipeline import BriefAlreadyExists, generate_brief
from ingest.sources.base import Source


class FakeSource(Source):
    name = "fake"

    def __init__(self, candidates):
        self._candidates = candidates

    def fetch(self, query, limit=10):
        return list(self._candidates)


def _fixed_candidates():
    return [
        {
            "title": "Recent Paper on Learning Sciences A",
            "authors": "A. One",
            "year": 2025,
            "source": "Test Venue",
            "doi": "10.1/one",
            "abstract": "About learning sciences and human-computer interaction.",
            "doc_type": "journal-article",
            "page_count": 10,
        },
        {
            "title": "Recent Paper on Accessibility B",
            "authors": "B. Two",
            "year": 2024,
            "source": "Test Venue",
            "doi": "10.1/two",
            "abstract": "About accessibility and design ethnography.",
            "doc_type": "journal-article",
            "page_count": 12,
        },
        {
            "title": "Old Foundational Paper C",
            "authors": "C. Three",
            "year": 1988,
            "source": "Test Venue",
            "doi": "10.1/three",
            "abstract": "A foundational text on human-computer interaction.",
            "doc_type": "book",
        },
        {
            "title": "Adjacent Discipline Paper D",
            "authors": "D. Four",
            "year": 2015,
            "source": "Test Venue",
            "doi": "10.1/four",
            "abstract": "About cognitive science and anthropology, not the core interests.",
            "doc_type": "journal-article",
            "page_count": 8,
        },
        {
            "title": "Another Relevant Paper E",
            "authors": "E. Five",
            "year": 2023,
            "source": "Test Venue",
            "doi": "10.1/five",
            "abstract": "Creativity and human-computer interaction.",
            "doc_type": "journal-article",
            "page_count": 14,
        },
        {
            "title": "Another Relevant Paper F",
            "authors": "F. Six",
            "year": 2022,
            "source": "Test Venue",
            "doi": "10.1/six",
            "abstract": "AI-mediated learning applications.",
            "doc_type": "journal-article",
            "page_count": 6,
        },
    ]


def test_generate_brief_produces_five_items(conn):
    profile = profile_mod.DEFAULT_PROFILE
    result = generate_brief(
        conn, "2026-07-30", profile,
        sources=[FakeSource(_fixed_candidates())],
    )
    assert result["item_count"] == 5

    brief = repo.get_brief_by_date(conn, "2026-07-30")
    items = repo.get_brief_items(conn, brief["id"])
    assert len(items) == 5


def test_generate_brief_raises_if_already_published(conn):
    profile = profile_mod.DEFAULT_PROFILE
    generate_brief(conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())])

    try:
        generate_brief(conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())])
        assert False, "expected BriefAlreadyExists"
    except BriefAlreadyExists:
        pass


def test_generate_brief_is_stable_after_publication(conn):
    """A second run for the same date (without --force) must not change
    the already-published items."""
    profile = profile_mod.DEFAULT_PROFILE
    generate_brief(conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())])
    brief = repo.get_brief_by_date(conn, "2026-07-30")
    original_titles = [item["title"] for item in repo.get_brief_items(conn, brief["id"])]

    try:
        generate_brief(conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())])
    except BriefAlreadyExists:
        pass

    items_after = repo.get_brief_items(conn, brief["id"])
    titles_after = [item["title"] for item in items_after]
    assert titles_after == original_titles


def test_generate_brief_force_regenerates(conn):
    profile = profile_mod.DEFAULT_PROFILE
    first = generate_brief(conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())])
    second = generate_brief(
        conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())], force=True
    )
    assert first["brief_id"] == second["brief_id"]  # same date -> same brief row, items replaced


def test_generate_brief_dry_run_writes_nothing(conn):
    profile = profile_mod.DEFAULT_PROFILE
    result = generate_brief(
        conn, "2026-07-30", profile, sources=[FakeSource(_fixed_candidates())], dry_run=True
    )
    assert "selected" in result
    assert repo.get_brief_by_date(conn, "2026-07-30") is None
