import json

import repo


def _insert_paper(conn, title="Test Paper"):
    return repo.insert_paper(conn, {
        "title": title,
        "authors": "A. Author",
        "year": 2024,
        "source": "Test Venue",
    })


def test_patch_tags_persists_as_list(client, conn):
    paper_id = _insert_paper(conn)

    resp = client.patch(
        f"/api/paper-state/{paper_id}",
        data=json.dumps({"tags": "AI, learning sciences, agency"}),
        content_type="application/json",
    )
    assert resp.status_code == 200

    state = repo.get_paper_state(conn, paper_id)
    assert state["tags"] == ["AI", "learning sciences", "agency"]


def test_patch_tags_accepts_list_payload(client, conn):
    paper_id = _insert_paper(conn)
    client.patch(
        f"/api/paper-state/{paper_id}",
        data=json.dumps({"tags": ["accessibility", "HCI"]}),
        content_type="application/json",
    )
    state = repo.get_paper_state(conn, paper_id)
    assert state["tags"] == ["accessibility", "HCI"]


def test_list_all_tags_counts_across_papers(conn):
    p1 = _insert_paper(conn, "Paper One")
    p2 = _insert_paper(conn, "Paper Two")
    repo.upsert_paper_state(conn, p1, tags=["hci", "learning"])
    repo.upsert_paper_state(conn, p2, tags=["hci"])

    counts = repo.list_all_tags(conn)
    assert counts["hci"] == 2
    assert counts["learning"] == 1


def test_list_papers_by_tag_filters_correctly(conn):
    p1 = _insert_paper(conn, "Paper One")
    p2 = _insert_paper(conn, "Paper Two")
    repo.upsert_paper_state(conn, p1, tags=["hci"])
    repo.upsert_paper_state(conn, p2, tags=["ethnography"])

    hci_papers = repo.list_papers_by_tag(conn, "hci")
    assert [p["id"] for p in hci_papers] == [p1]


def test_tags_page_renders_tag_and_papers(client, conn):
    p1 = _insert_paper(conn, "Paper About Accessibility")
    repo.upsert_paper_state(conn, p1, tags=["accessibility"])

    resp = client.get("/tags/accessibility")
    body = resp.get_data(as_text=True)
    assert "Paper About Accessibility" in body
