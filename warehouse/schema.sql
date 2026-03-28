-- warehouse/schema.sql
-- Run once to set up the database before db_loader.py
-- psql -U postgres -d internships -f warehouse/schema.sql

-- ── Schema ───────────────────────────────────────────────────────────────────
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS marts;

-- ── Raw internships (landing table – mirrors the scraper output) ─────────────
CREATE TABLE IF NOT EXISTS raw.internships (
    id                      BIGSERIAL PRIMARY KEY,

    -- Core fields
    name                    TEXT,
    company_name            TEXT,
    location                TEXT,
    start_date              TEXT,
    apply_by                TEXT,
    stipend                 TEXT,
    applicants              TEXT,
    duration                TEXT,
    number_of_openings      TEXT,
    website_link            TEXT,

    -- Long-form text
    about_the_internship    TEXT,
    skills_required         TEXT,
    who_can_apply           TEXT,
    activity_on_internshala TEXT,

    -- Metadata
    detail_url              TEXT UNIQUE NOT NULL,   -- deduplication key
    scraped_at              TIMESTAMPTZ,
    loaded_at               TIMESTAMPTZ DEFAULT NOW()
);

-- Index for the dbt staging models
CREATE INDEX IF NOT EXISTS idx_raw_internships_company  ON raw.internships (company_name);
CREATE INDEX IF NOT EXISTS idx_raw_internships_location ON raw.internships (location);
CREATE INDEX IF NOT EXISTS idx_raw_internships_scraped  ON raw.internships (scraped_at);