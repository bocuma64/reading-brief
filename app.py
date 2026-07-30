"""Academic Reading Brief -- a small, server-rendered Flask app.

Deliberately not an app factory / blueprints setup: one module, one
Flask instance, a dozen routes. Splitting this up would add indirection
without adding capability at this size."""

import datetime as dt

from flask import Flask, abort, jsonify, render_template, redirect, request, url_for

import config
import db
import profile as profile_mod
import repo

app = Flask(__name__)
app.config["SECRET_KEY"] = config.SECRET_KEY

FEEDBACK_VALUES = {"more_like_this", "less_like_this", "not_relevant"}


@app.template_filter("long_date")
def long_date(date_str):
    parsed = dt.date.fromisoformat(date_str)
    return f"{parsed.strftime('%A, %B')} {parsed.day}, {parsed.year}"


def _with_state(conn, item):
    state = repo.get_paper_state(conn, item["paper_id"])
    merged = dict(item)
    merged["state"] = state
    return merged


@app.route("/")
def index():
    return redirect(url_for("brief_for_date", date_str=dt.date.today().isoformat()))


@app.route("/brief/<date_str>")
def brief_for_date(date_str):
    try:
        dt.date.fromisoformat(date_str)
    except ValueError:
        abort(404)

    conn = db.get_connection()
    brief = repo.get_brief_by_date(conn, date_str)
    items = []
    if brief:
        items = [_with_state(conn, item) for item in repo.get_brief_items(conn, brief["id"])]

    prev_date = repo.get_adjacent_brief_date(conn, date_str, "prev")
    next_date = repo.get_adjacent_brief_date(conn, date_str, "next")
    conn.close()

    return render_template(
        "brief.html",
        date_str=date_str,
        today_str=dt.date.today().isoformat(),
        items=items,
        prev_date=prev_date,
        next_date=next_date,
    )


@app.route("/saved")
def saved():
    conn = db.get_connection()
    papers = repo.list_saved_papers(conn)
    conn.close()
    return render_template("saved.html", papers=papers)


@app.route("/tags")
def tags_index():
    conn = db.get_connection()
    tag_counts = repo.list_all_tags(conn)
    conn.close()
    return render_template("tags.html", tag_counts=tag_counts, active_tag=None, papers=None)


@app.route("/tags/<tag>")
def tags_detail(tag):
    conn = db.get_connection()
    tag_counts = repo.list_all_tags(conn)
    papers = repo.list_papers_by_tag(conn, tag)
    conn.close()
    return render_template("tags.html", tag_counts=tag_counts, active_tag=tag, papers=papers)


@app.route("/api/paper-state/<int:paper_id>", methods=["PATCH"])
def api_update_paper_state(paper_id):
    conn = db.get_connection()
    if repo.get_paper(conn, paper_id) is None:
        conn.close()
        return jsonify({"error": "not found"}), 404

    payload = request.get_json(silent=True) or {}
    fields = {}

    if "note" in payload:
        fields["note"] = str(payload["note"])[:5000]
    if "summary" in payload:
        fields["summary"] = str(payload["summary"])[:2000]
        fields["summary_source"] = None  # user-edited summary is no longer abstract-derived
    if "tags" in payload:
        tags = payload["tags"]
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        fields["tags"] = [str(t)[:40] for t in tags][:20]
    if "saved" in payload:
        fields["saved"] = 1 if payload["saved"] else 0
    if "read" in payload:
        fields["read"] = 1 if payload["read"] else 0

    state = repo.upsert_paper_state(conn, paper_id, **fields)
    conn.close()
    saved_at = dt.datetime.now(dt.timezone.utc).isoformat().replace("+00:00", "Z")
    return jsonify({"status": "ok", "state": state, "saved_at": saved_at})


@app.route("/api/paper-state/<int:paper_id>/feedback", methods=["POST"])
def api_feedback(paper_id):
    conn = db.get_connection()
    if repo.get_paper(conn, paper_id) is None:
        conn.close()
        return jsonify({"error": "not found"}), 404

    payload = request.get_json(silent=True) or {}
    feedback = payload.get("feedback")
    if feedback not in FEEDBACK_VALUES:
        conn.close()
        return jsonify({"error": "invalid feedback value"}), 400

    state = repo.upsert_paper_state(conn, paper_id, feedback=feedback)

    profile = profile_mod.load_profile()
    profile = profile_mod.apply_feedback(profile, feedback)
    profile_mod.save_profile(profile)

    conn.close()
    return jsonify({"status": "ok", "state": state})


if __name__ == "__main__":
    conn = db.get_connection()
    db.init_db(conn)
    conn.close()
    app.run(debug=True)
