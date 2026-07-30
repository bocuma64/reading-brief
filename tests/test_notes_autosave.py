import json

import repo


def _insert_paper(conn):
    return repo.insert_paper(conn, {
        "title": "Test Paper",
        "authors": "A. Author",
        "year": 2024,
        "source": "Test Venue",
    })


def test_patch_note_persists(client, conn):
    paper_id = _insert_paper(conn)

    resp = client.patch(
        f"/api/paper-state/{paper_id}",
        data=json.dumps({"note": "This connects to my thesis chapter 2."}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["saved_at"]

    state = repo.get_paper_state(conn, paper_id)
    assert state["note"] == "This connects to my thesis chapter 2."


def test_patch_summary_marks_source_as_user_edited(client, conn):
    paper_id = _insert_paper(conn)
    repo.upsert_paper_state(conn, paper_id, summary="original", summary_source="abstract")

    client.patch(
        f"/api/paper-state/{paper_id}",
        data=json.dumps({"summary": "my own rewritten summary"}),
        content_type="application/json",
    )

    state = repo.get_paper_state(conn, paper_id)
    assert state["summary"] == "my own rewritten summary"
    assert state["summary_source"] is None


def test_patch_unknown_paper_returns_404(client, conn):
    resp = client.patch(
        "/api/paper-state/99999",
        data=json.dumps({"note": "x"}),
        content_type="application/json",
    )
    assert resp.status_code == 404


def test_patch_note_is_idempotent_across_repeated_saves(client, conn):
    paper_id = _insert_paper(conn)
    for text in ["draft one", "draft two", "final draft"]:
        client.patch(
            f"/api/paper-state/{paper_id}",
            data=json.dumps({"note": text}),
            content_type="application/json",
        )
    state = repo.get_paper_state(conn, paper_id)
    assert state["note"] == "final draft"
