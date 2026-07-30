# Academic Reading Brief

A hyper-minimal daily reading feed: five academic papers a day, chosen by a
transparent scoring formula, presented as plain HTML with almost no visual
styling. No infinite scroll, no engagement metrics, no dashboards.

## Quick start

```bash
cd reading-brief
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env              # optional, all values have safe defaults
python manage.py seed             # creates data/reading_brief.db with 5 sample papers
                                   # and three days of sample briefs
python -m flask --app app run
```

Open http://127.0.0.1:5000 — you'll land on today's brief. If today's date
has no generated brief, the sample data covers "today" and the two days
before it, so day navigation has something to click through immediately.

Run the test suite with:

```bash
pytest
```

## What's in milestone one vs. the live pipeline

Per the project brief, this was built in two stages:

1. **The reading experience first.** `python manage.py seed` loads five real,
   hand-picked papers (see `data/seed_papers.json`) and three days of static
   briefs, so the interface — day navigation, PDF/abstract links, inline
   editable tags/notes/summary, save/read state — can be exercised end to end
   without any network access or API keys.
2. **Live ingestion**, layered on top: `python manage.py generate-brief`
   fetches real candidates from OpenAlex, Semantic Scholar, Crossref, arXiv,
   and PubMed, deduplicates them, scores them against your profile, and
   writes a five-item brief for a given date.

Both write to the same database and the same UI reads either.

## Generating a live brief

```bash
python manage.py generate-brief --date 2026-07-30            # generate and store
python manage.py generate-brief --date 2026-07-30 --dry-run   # show candidate scores, write nothing
python manage.py generate-brief --date 2026-07-30 --force     # regenerate, replacing existing items
python manage.py generate-brief                                # defaults --date to today
```

A brief is **stable once published**: running `generate-brief` again for a
date that already has one raises an error and writes nothing, unless you
pass `--force`. This matches the product requirement that a day's brief
should not silently change after publication.

### Scheduling it daily

Example configs are in `scripts/`:

- `scripts/daily_job.sh` + `scripts/reading-brief.cron` (Linux/macOS, cron)
- `scripts/daily_job.ps1` + `scripts/windows_task_scheduler.md` (Windows, Task Scheduler)

Both just call `python manage.py generate-brief` once a day and log output
to `logs/daily_job.log`.

## Environment variables

All optional — every adapter and the LLM integration degrade gracefully
when a key is missing. See `.env.example` for the full list:

| Variable | Purpose |
|---|---|
| `DATABASE_PATH` | SQLite file location (default `data/reading_brief.db`) |
| `SECRET_KEY` | Flask session/cookie signing (only relevant if you add auth later) |
| `UNPAYWALL_EMAIL` | Required by Unpaywall's terms of service to resolve legal OA PDFs by DOI. Without it, PDF resolution for DOI-only candidates is skipped and they fall back to a publisher-page link. |
| `SEMANTIC_SCHOLAR_API_KEY` | Optional, raises Semantic Scholar's rate limit |
| `PUBMED_API_KEY` | Optional, raises NCBI E-utilities rate limit |
| `ANTHROPIC_API_KEY` / `ANTHROPIC_MODEL` | If set, used to draft the "why this is here" line and the optional summary. If unset, a deterministic template is used instead — the app never depends on an LLM call to function. |

## Database schema

See `schema.sql` for the authoritative definition. Summary:

- **paper** — one row per unique paper (deduplicated by DOI, arXiv ID, or
  canonical URL), including resolved links and a computed reading-time
  estimate.
- **daily_brief** — one row per published date.
- **daily_brief_item** — the five (paper, position, category, why_selected,
  score) rows that make up a brief. `category` is one of `relevant`,
  `foundational`, `adjacent`, `serendipitous`.
- **user_paper_state** — per-paper user data: tags, note, summary,
  saved/read flags, feedback. One row per paper, created lazily on first
  edit.

There's no `user_profile` table — the profile (interests, preferred
authors/sources, exclusions, balance, ranking weights, PDF-open preference)
lives in `data/profile.json`, a small hand-editable JSON file, per the
brief's "small editable configuration file" option. It's created with
sensible defaults on first run. Edit it directly, or let the in-page
feedback buttons (More/Less like this, Not relevant) nudge
`ranking_weights.topic_match` automatically.

## Sample seed data

`data/seed_papers.json` contains five real, verifiable papers spanning the
requested mix (two relevant/recent, one foundational, one adjacent, one
serendipitous):

- Park et al., *Generative Agents* (2023) — relevant
- Bansal et al., *Does the Whole Exceed its Parts?* (2021) — relevant
- Suchman, *Plans and Situated Actions* (1987) — foundational
- Hutchins, *Cognition in the Wild* (1995) — adjacent (cognitive science / anthropology)
- Papert, *Mindstorms* (1980) — serendipitous

The three older, pre-web works don't have a legal open-access PDF to link
to, so their `pdf_url`/`abstract_url`/`publisher_url` are intentionally left
empty — this also exercises the "no link available" fallback state in the
UI honestly, rather than fabricating a link.

## Major technical decisions

**Server-rendered Flask + Jinja, no client framework.** The brief calls for
this explicitly, and the app's interaction surface (read a list, edit a few
text fields, click day-nav) doesn't benefit from client-side routing or a
virtual DOM. The only JavaScript is `static/app.js` (~150 lines,
dependency-free): debounced autosave via `fetch`, button state toggles, and
the PDF-open-preference behavior.

**Raw `sqlite3`, no ORM.** Five tables, a handful of queries — SQLAlchemy
would add a layer of abstraction over SQL that's already short and legible
in `schema.sql` and `repo.py`.

**Transparent weighted scoring, not a recommender model.** `ingest/ranking.py`
scores each candidate as a sum of named contributions (topic match,
preferred author/source, recency; exclusions apply a large negative
penalty) and prints the full breakdown in `--dry-run`. Category assignment
(relevant/foundational/adjacent/serendipitous) is rule-based: age threshold
for foundational, adjacent-topic-only match for adjacent, a
seeded-by-date random pick from the remaining pool for serendipitous (so
it's reproducible for a given date, not re-randomized on every view).

**Deterministic dedup, LLM only for prose.** Duplicate detection
(`ingest/dedupe.py`) uses DOI/arXiv-ID/canonical-URL matching plus a title
similarity threshold — no ML, no LLM call. The LLM (optional, via
`ANTHROPIC_API_KEY`) is used only where the brief calls it out as
appropriate: writing the "why this is here" sentence and the optional
one-line summary. Both fall back to a template when no key is configured,
and summaries are always labeled and treated as abstract-derived — the
pipeline never fetches full text, so it never claims to.

**Honest PDF handling, no scraping.** `pdf_url` is only ever set to a
confirmed open-access location (arXiv, or Unpaywall's resolution of a DOI).
Everything else gets a "Publisher page" link instead of a PDF link that
would 404 or hit a paywall. The client-side PDF-open preference
(same tab / new tab / embedded `<iframe>`) is remembered in
`localStorage`, since it's a per-browser UI preference, not account data.

**Recency dedup across days.** `generate-brief` excludes candidates shown in
the last 30 days (`config.RECENT_LOOKBACK_DAYS_FOR_DEDUPE`), except
foundational picks, which are allowed to recur since they're explicitly
"worth revisiting."

## Project structure

```
reading-brief/
  app.py                  Flask routes
  config.py                Environment configuration
  db.py, schema.sql        SQLite connection + schema
  repo.py                  Data-access functions
  profile.py                User profile (data/profile.json) load/save
  manage.py                 CLI: seed, generate-brief
  ingest/
    pipeline.py              fetch -> dedupe -> rank -> select -> enrich -> store
    dedupe.py, ranking.py, reading_time.py, explain.py
    sources/                 One adapter per external API
  templates/, static/       Server-rendered HTML + minimal CSS/JS
  data/                      seed_papers.json, profile.json (generated)
  scripts/                   Scheduled-job examples (cron, Windows Task Scheduler)
  tests/
```
