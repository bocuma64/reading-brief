"""Regression tests for source-adapter normalization bugs found when the
pipeline was first run against the real APIs:

1. OpenAlex's open_access.oa_url can be a landing page, not a PDF --
   pdf_url must only come from a location OpenAlex marks as a direct file.
2. Some publishers (Elsevier especially) use an article number as both
   first_page and last_page, which looks like a real 1-page document and
   produces a nonsensical reading-time estimate.
3. Crossref abstracts sometimes carry raw JATS XML markup that must not
   leak into the page as literal tag text.
4. OpenAlex 'works' representing edited volumes can list the same author
   once per chapter.
"""

from ingest.sources.crossref import _clean_abstract, _page_count
from ingest.sources.openalex import _dedupe_authors, _direct_pdf_url, _page_count_from_biblio


def test_openalex_pdf_url_ignored_when_oa_url_is_landing_page_only():
    item = {
        "best_oa_location": {"is_oa": True, "landing_page_url": "https://doi.org/10.1/x", "pdf_url": None},
        "primary_location": {"is_oa": True, "landing_page_url": "https://doi.org/10.1/x", "pdf_url": None},
        "open_access": {"is_oa": True, "oa_url": "https://doi.org/10.1/x"},
    }
    assert _direct_pdf_url(item) is None


def test_openalex_pdf_url_used_when_best_oa_location_has_real_pdf():
    item = {
        "best_oa_location": {"is_oa": True, "pdf_url": "https://arxiv.org/pdf/2304.03442"},
        "primary_location": {"is_oa": False, "pdf_url": None},
    }
    assert _direct_pdf_url(item) == "https://arxiv.org/pdf/2304.03442"


def test_openalex_pdf_url_rejects_doi_resolver_link_even_if_labeled_pdf_url():
    """Regression: observed live for an Elsevier hybrid-OA article --
    OpenAlex's own best_oa_location.pdf_url was just the doi.org redirect,
    which is never a raw file and must not be labeled 'Read PDF'."""
    item = {
        "best_oa_location": {"is_oa": True, "pdf_url": "https://doi.org/10.1016/j.caeai.2025.100393"},
        "primary_location": {"is_oa": True, "pdf_url": "https://doi.org/10.1016/j.caeai.2025.100393"},
    }
    assert _direct_pdf_url(item) is None


def test_openalex_page_count_none_when_first_equals_last_page():
    """Regression: Elsevier article-number records had first_page ==
    last_page == '100393', which previously produced page_count=1 and a
    nonsensical ~2 minute reading-time estimate."""
    assert _page_count_from_biblio({"first_page": "100393", "last_page": "100393"}) is None


def test_openalex_page_count_valid_when_pages_differ():
    assert _page_count_from_biblio({"first_page": "12", "last_page": "34"}) == 23


def test_openalex_page_count_none_when_missing():
    assert _page_count_from_biblio({}) is None


def test_openalex_dedupe_authors_preserves_order_and_removes_repeats():
    names = ["R. Keith Sawyer", "John D. Bransford", "R. Keith Sawyer", "R. Keith Sawyer", "Yasmin B. Kafai"]
    assert _dedupe_authors(names) == ["R. Keith Sawyer", "John D. Bransford", "Yasmin B. Kafai"]


def test_crossref_page_count_none_when_equal():
    assert _page_count({"page": "100393-100393"}) is None


def test_crossref_page_count_valid_range():
    assert _page_count({"page": "179-203"}) == 25


def test_crossref_page_count_none_when_no_range():
    assert _page_count({"page": "e100393"}) is None
    assert _page_count({}) is None


def test_crossref_clean_abstract_strips_jats_tags():
    raw = "<jats:p>The rapid adoption of <jats:italic>GenAI</jats:italic> has destabilized assessment.</jats:p>"
    assert _clean_abstract(raw) == "The rapid adoption of GenAI has destabilized assessment."


def test_crossref_clean_abstract_handles_none():
    assert _clean_abstract(None) is None
    assert _clean_abstract("") is None
