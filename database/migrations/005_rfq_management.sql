-- 005: Requests for Quotation. Quotes now answer a specific RFQ, so the engine
-- only compares quotes for the same items.

CREATE TABLE IF NOT EXISTS rfqs (
    id                SERIAL PRIMARY KEY,
    rfq_number        VARCHAR(30) NOT NULL UNIQUE,
    title             VARCHAR(200) NOT NULL,
    description       TEXT,
    status            VARCHAR(20) NOT NULL DEFAULT 'open'
                      CHECK (status IN ('draft', 'open', 'closed', 'awarded', 'cancelled')),
    due_date          DATE,
    awarded_quote_id  INTEGER,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS rfq_items (
    id            SERIAL PRIMARY KEY,
    rfq_id        INTEGER NOT NULL REFERENCES rfqs(id) ON DELETE CASCADE,
    description   VARCHAR(300) NOT NULL,
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit          VARCHAR(20) NOT NULL DEFAULT 'nos',
    target_price  DECIMAL(12,2) CHECK (target_price IS NULL OR target_price > 0)
);

-- Which vendors were asked to quote (many-to-many).
CREATE TABLE IF NOT EXISTS rfq_invitations (
    rfq_id      INTEGER NOT NULL REFERENCES rfqs(id) ON DELETE CASCADE,
    vendor_id   INTEGER NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    invited_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (rfq_id, vendor_id)
);

ALTER TABLE quotes ADD COLUMN IF NOT EXISTS rfq_id INTEGER REFERENCES rfqs(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_quotes_rfq ON quotes(rfq_id);

ALTER TABLE rfqs DROP CONSTRAINT IF EXISTS fk_rfqs_awarded_quote;
ALTER TABLE rfqs ADD CONSTRAINT fk_rfqs_awarded_quote
    FOREIGN KEY (awarded_quote_id) REFERENCES quotes(id) ON DELETE SET NULL;
