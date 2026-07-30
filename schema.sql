-- Academic Reading Brief -- SQLite schema
-- Single-user, local-first. No auth tables.

CREATE TABLE IF NOT EXISTS paper (
    id                          INTEGER PRIMARY KEY AUTOINCREMENT,
    title                       TEXT NOT NULL,
    authors                     TEXT NOT NULL,          -- display string, "Last, First; Last, First"
    year                        INTEGER,
    source                      TEXT,                    -- journal / venue / repository name
    doi                         TEXT,
    arxiv_id                    TEXT,
    canonical_url               TEXT,                    -- stable dedupe key when no DOI/arXiv id
    abstract_url                TEXT,
    pdf_url                     TEXT,                    -- set ONLY for confirmed legal open-access PDFs
    publisher_url               TEXT,
    abstract                    TEXT,
    tags                        TEXT,                    -- JSON array, system-suggested topic tags
    estimated_reading_minutes   INTEGER,
    reading_time_basis          TEXT,                    -- 'word_count' | 'page_count' | 'doc_type_default'
    doc_type                    TEXT,                    -- 'journal-article' | 'preprint' | 'conference-paper' | ...
    created_at                  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_paper_doi ON paper(doi) WHERE doi IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_paper_arxiv_id ON paper(arxiv_id) WHERE arxiv_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_paper_canonical_url ON paper(canonical_url);

CREATE TABLE IF NOT EXISTS daily_brief (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    date        TEXT NOT NULL UNIQUE,   -- 'YYYY-MM-DD'
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE IF NOT EXISTS daily_brief_item (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    brief_id        INTEGER NOT NULL REFERENCES daily_brief(id) ON DELETE CASCADE,
    paper_id        INTEGER NOT NULL REFERENCES paper(id) ON DELETE CASCADE,
    position        INTEGER NOT NULL,        -- 1..5, display order
    why_selected    TEXT NOT NULL,
    category        TEXT NOT NULL CHECK (category IN ('relevant', 'foundational', 'adjacent', 'serendipitous')),
    score           REAL,                     -- transparent ranking score at selection time
    why_source      TEXT NOT NULL DEFAULT 'template',  -- 'template' | 'llm'
    UNIQUE (brief_id, paper_id),
    UNIQUE (brief_id, position)
);

CREATE INDEX IF NOT EXISTS idx_brief_item_brief ON daily_brief_item(brief_id);

CREATE TABLE IF NOT EXISTS user_paper_state (
    paper_id    INTEGER PRIMARY KEY REFERENCES paper(id) ON DELETE CASCADE,
    tags        TEXT NOT NULL DEFAULT '[]',   -- JSON array of user tags
    note        TEXT NOT NULL DEFAULT '',
    summary     TEXT NOT NULL DEFAULT '',
    summary_source TEXT,                       -- 'abstract' | 'fulltext' | NULL (user-written)
    saved       INTEGER NOT NULL DEFAULT 0,    -- 0/1
    read        INTEGER NOT NULL DEFAULT 0,    -- 0/1
    feedback    TEXT,                          -- 'more_like_this' | 'less_like_this' | 'not_relevant' | NULL
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
