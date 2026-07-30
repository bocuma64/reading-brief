from ingest.dedupe import dedupe_candidates, is_duplicate_of_existing


def _candidate(**overrides):
    base = {
        "title": "Generative Agents: Interactive Simulacra of Human Behavior",
        "authors": "Park; Bernstein",
        "year": 2023,
        "doi": None,
        "arxiv_id": "2304.03442",
        "canonical_url": "https://arxiv.org/abs/2304.03442",
        "abstract": "agents that plan and reflect",
    }
    base.update(overrides)
    return base


def test_same_arxiv_id_is_deduped():
    candidates = [_candidate(origin="arxiv"), _candidate(origin="semantic_scholar", pdf_url="https://x/pdf")]
    result = dedupe_candidates(candidates)
    assert len(result) == 1


def test_same_doi_is_deduped_even_with_different_title_case():
    candidates = [
        _candidate(arxiv_id=None, doi="10.1145/353485.353487", title="Distributed Cognition"),
        _candidate(arxiv_id=None, doi="10.1145/353485.353487", title="distributed cognition"),
    ]
    result = dedupe_candidates(candidates)
    assert len(result) == 1


def test_similar_titles_without_shared_ids_are_deduped():
    candidates = [
        _candidate(arxiv_id=None, canonical_url=None, title="Cognition in the Wild"),
        _candidate(arxiv_id=None, canonical_url=None, title="Cognition in the wild!"),
    ]
    result = dedupe_candidates(candidates)
    assert len(result) == 1


def test_distinct_papers_are_kept_separate():
    candidates = [
        _candidate(arxiv_id="2304.03442", canonical_url="a", title="Generative Agents"),
        _candidate(arxiv_id="2006.14779", canonical_url="b", title="Does the Whole Exceed its Parts?"),
    ]
    result = dedupe_candidates(candidates)
    assert len(result) == 2


def test_merge_fills_missing_fields_from_duplicate():
    first = _candidate(pdf_url=None)
    second = _candidate(pdf_url="https://arxiv.org/pdf/2304.03442")
    result = dedupe_candidates([first, second])
    assert result[0]["pdf_url"] == "https://arxiv.org/pdf/2304.03442"


def test_is_duplicate_of_existing_matches_by_doi():
    candidate = _candidate(doi="10.1/x")
    existing = [{"doi": "10.1/x", "arxiv_id": None, "canonical_url": None, "title": "Other title"}]
    assert is_duplicate_of_existing(candidate, existing) is True


def test_is_duplicate_of_existing_false_when_nothing_matches():
    candidate = _candidate(doi="10.1/x", arxiv_id="1", canonical_url="u")
    existing = [{"doi": "10.2/y", "arxiv_id": "2", "canonical_url": "v", "title": "Totally different paper"}]
    assert is_duplicate_of_existing(candidate, existing) is False
