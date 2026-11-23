-- 006: audit trail for AI PDF extraction and where each quote came from

CREATE TABLE IF NOT EXISTS extraction_logs (
    id               SERIAL PRIMARY KEY,
    source_file      VARCHAR(255) NOT NULL,
    file_sha256      CHAR(64) NOT NULL,
    method           VARCHAR(20) NOT NULL,            -- hybrid | rules
    model            VARCHAR(60),
    duration_ms      INTEGER,
    raw_json         JSONB NOT NULL,                  -- values as written in the PDF
    extracted_json   JSONB NOT NULL,                  -- cleaned values proposed by the engine
    saved_json       JSONB,                           -- values after human review
    warnings         JSONB NOT NULL DEFAULT '[]',
    status           VARCHAR(20) NOT NULL DEFAULT 'previewed'
                     CHECK (status IN ('previewed', 'saved', 'rejected')),
    vendor_id        INTEGER REFERENCES vendors(id) ON DELETE SET NULL,
    quote_id         INTEGER REFERENCES quotes(id) ON DELETE SET NULL,
    rfq_id           INTEGER REFERENCES rfqs(id) ON DELETE SET NULL,
    vendor_created   BOOLEAN NOT NULL DEFAULT FALSE,
    corrected_fields JSONB NOT NULL DEFAULT '[]',     -- fields the reviewer changed
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    saved_at         TIMESTAMP
);

-- The same PDF can be previewed many times but saved only once.
CREATE UNIQUE INDEX IF NOT EXISTS uq_extraction_saved_file
    ON extraction_logs(file_sha256) WHERE status = 'saved';

ALTER TABLE quotes ADD COLUMN IF NOT EXISTS source VARCHAR(20) NOT NULL DEFAULT 'manual'
    CHECK (source IN ('manual', 'rfq_file', 'ai_pdf'));
