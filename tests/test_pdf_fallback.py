import repo


def _make_brief_with_paper(conn, **paper_overrides):
    paper = {
        "title": "Test Paper",
        "authors": "A. Author",
        "year": 2024,
        "source": "Test Venue",
        "abstract": "An abstract.",
        "tags": [],
        "estimated_reading_minutes": 20,
        "reading_time_basis": "page_count",
        "doc_type": "journal-article",
    }
    paper.update(paper_overrides)
    paper_id = repo.insert_paper(conn, paper)
    brief_id = repo.create_brief(conn, "2026-07-30")
    repo.add_brief_item(
        conn, brief_id=brief_id, paper_id=paper_id, position=1,
        why_selected="Because.", category="relevant", score=1.0, why_source="template",
    )
    return paper_id


def test_pdf_link_shown_when_pdf_url_present(client, conn):
    _make_brief_with_paper(conn, pdf_url="https://arxiv.org/pdf/2304.03442", publisher_url=None)
    resp = client.get("/brief/2026-07-30")
    body = resp.get_data(as_text=True)
    assert "Read PDF" in body
    assert "Publisher page" not in body


def test_publisher_page_fallback_when_no_pdf_url(client, conn):
    _make_brief_with_paper(conn, pdf_url=None, publisher_url="https://example.org/paper")
    resp = client.get("/brief/2026-07-30")
    body = resp.get_data(as_text=True)
    assert "Read PDF" not in body
    assert "Publisher page" in body
    assert "https://example.org/paper" in body


def test_no_link_available_when_nothing_resolves(client, conn):
    _make_brief_with_paper(conn, pdf_url=None, publisher_url=None, abstract_url=None)
    resp = client.get("/brief/2026-07-30")
    body = resp.get_data(as_text=True)
    assert "Read PDF" not in body
    assert "Publisher page" not in body
    assert "No link available" in body


def test_pdf_link_never_labeled_as_publisher_page(client, conn):
    """A PDF link must never be mislabeled -- when we have a real OA PDF it
    says 'Read PDF', never 'Publisher page' pretending to be a PDF."""
    _make_brief_with_paper(
        conn, pdf_url="https://arxiv.org/pdf/2304.03442",
        publisher_url="https://arxiv.org/abs/2304.03442",
    )
    resp = client.get("/brief/2026-07-30")
    body = resp.get_data(as_text=True)
    assert "Read PDF" in body
    assert "Publisher page" not in body
