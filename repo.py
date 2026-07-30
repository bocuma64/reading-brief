"""Data-access functions shared by the Flask app and the CLI. Plain SQL,
returns dicts (not sqlite3.Row) so templates and JSON responses can use the
same shape."""

import json

from db import get_connection


def _row_to_dict(row):
    return dict(row) if row is not None else None


def get_paper(conn, paper_id):
    row = conn.execute("SELECT * FROM paper WHERE id = ?", (paper_id,)).fetchone()
    return _row_to_dict(row)


def find_paper_by_identity(conn, doi=None, arxiv_id=None, canonical_url=None):
    if doi:
        row = conn.execute("SELECT * FROM paper WHERE doi = ?", (doi,)).fetchone()
        if row:
            return _row_to_dict(row)
    if arxiv_id:
        row = conn.execute("SELECT * FROM paper WHERE arxiv_id = ?", (arxiv_id,)).fetchone()
        if row:
            return _row_to_dict(row)
    if canonical_url:
        row = conn.execute(
            "SELECT * FROM paper WHERE canonical_url = ?", (canonical_url,)
        ).fetchone()
        if row:
            return _row_to_dict(row)
    return None


def insert_paper(conn, paper):
    cur = conn.execute(
        """
        INSERT INTO paper (
            title, authors, year, source, doi, arxiv_id, canonical_url,
            abstract_url, pdf_url, publisher_url, abstract, tags,
            estimated_reading_minutes, reading_time_basis, doc_type
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            paper["title"],
            paper["authors"],
            paper.get("year"),
            paper.get("source"),
            paper.get("doi"),
            paper.get("arxiv_id"),
            paper.get("canonical_url"),
            paper.get("abstract_url"),
            paper.get("pdf_url"),
            paper.get("publisher_url"),
            paper.get("abstract"),
            json.dumps(paper.get("tags") or []),
            paper.get("estimated_reading_minutes"),
            paper.get("reading_time_basis"),
            paper.get("doc_type"),
        ),
    )
    conn.commit()
    return cur.lastrowid


def get_brief_by_date(conn, date_str):
    row = conn.execute("SELECT * FROM daily_brief WHERE date = ?", (date_str,)).fetchone()
    return _row_to_dict(row)


def create_brief(conn, date_str):
    cur = conn.execute("INSERT INTO daily_brief (date) VALUES (?)", (date_str,))
    conn.commit()
    return cur.lastrowid


def delete_brief_items(conn, brief_id):
    conn.execute("DELETE FROM daily_brief_item WHERE brief_id = ?", (brief_id,))
    conn.commit()


def add_brief_item(conn, brief_id, paper_id, position, why_selected, category, score, why_source):
    conn.execute(
        """
        INSERT INTO daily_brief_item (brief_id, paper_id, position, why_selected, category, score, why_source)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (brief_id, paper_id, position, why_selected, category, score, why_source),
    )
    conn.commit()


def get_brief_items(conn, brief_id):
    rows = conn.execute(
        """
        SELECT bi.*, p.*
        FROM daily_brief_item bi
        JOIN paper p ON p.id = bi.paper_id
        WHERE bi.brief_id = ?
        ORDER BY bi.position ASC
        """,
        (brief_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_all_brief_dates(conn):
    rows = conn.execute("SELECT date FROM daily_brief ORDER BY date ASC").fetchall()
    return [row["date"] for row in rows]


def get_adjacent_brief_date(conn, date_str, direction):
    """direction: 'prev' or 'next'. Returns the nearest existing brief date."""
    if direction == "prev":
        row = conn.execute(
            "SELECT date FROM daily_brief WHERE date < ? ORDER BY date DESC LIMIT 1",
            (date_str,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT date FROM daily_brief WHERE date > ? ORDER BY date ASC LIMIT 1",
            (date_str,),
        ).fetchone()
    return row["date"] if row else None


def get_paper_state(conn, paper_id):
    row = conn.execute(
        "SELECT * FROM user_paper_state WHERE paper_id = ?", (paper_id,)
    ).fetchone()
    if row is None:
        return {
            "paper_id": paper_id,
            "tags": [],
            "note": "",
            "summary": "",
            "summary_source": None,
            "saved": False,
            "read": False,
            "feedback": None,
        }
    d = dict(row)
    d["tags"] = json.loads(d["tags"] or "[]")
    d["saved"] = bool(d["saved"])
    d["read"] = bool(d["read"])
    return d


def upsert_paper_state(conn, paper_id, **fields):
    existing = conn.execute(
        "SELECT paper_id FROM user_paper_state WHERE paper_id = ?", (paper_id,)
    ).fetchone()

    if "tags" in fields and not isinstance(fields["tags"], str):
        fields["tags"] = json.dumps(fields["tags"])

    if existing is None:
        conn.execute(
            "INSERT INTO user_paper_state (paper_id) VALUES (?)", (paper_id,)
        )

    if fields:
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [paper_id]
        conn.execute(
            f"UPDATE user_paper_state SET {set_clause}, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now') "
            f"WHERE paper_id = ?",
            values,
        )
    conn.commit()
    return get_paper_state(conn, paper_id)


def list_saved_papers(conn):
    rows = conn.execute(
        """
        SELECT p.*, s.tags AS user_tags, s.note, s.summary, s.saved, s.read, s.feedback
        FROM user_paper_state s
        JOIN paper p ON p.id = s.paper_id
        WHERE s.saved = 1
        ORDER BY s.updated_at DESC
        """
    ).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        d["tags"] = json.loads(d.pop("user_tags") or "[]")
        out.append(d)
    return out


def list_all_tags(conn):
    rows = conn.execute("SELECT tags FROM user_paper_state WHERE tags != '[]'").fetchall()
    counts = {}
    for row in rows:
        for tag in json.loads(row["tags"] or "[]"):
            counts[tag] = counts.get(tag, 0) + 1
    return counts


def list_papers_by_tag(conn, tag):
    rows = conn.execute(
        """
        SELECT p.*, s.tags AS user_tags, s.note, s.summary, s.saved, s.read, s.feedback
        FROM user_paper_state s
        JOIN paper p ON p.id = s.paper_id
        WHERE s.tags != '[]'
        """
    ).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        d["tags"] = json.loads(d.pop("user_tags") or "[]")
        if tag in d["tags"]:
            out.append(d)
    return out


def recent_paper_identities(conn, since_date_str):
    """Used by dedupe/selection to avoid repeating recently shown papers."""
    rows = conn.execute(
        """
        SELECT DISTINCT p.doi, p.arxiv_id, p.canonical_url, p.id
        FROM daily_brief_item bi
        JOIN daily_brief b ON b.id = bi.brief_id
        JOIN paper p ON p.id = bi.paper_id
        WHERE b.date >= ?
        """,
        (since_date_str,),
    ).fetchall()
    return [dict(row) for row in rows]
