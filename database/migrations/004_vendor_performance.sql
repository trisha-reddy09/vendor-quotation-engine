-- 004: historical vendor performance (deliveries) and a "reliability" ranking criterion

CREATE TABLE IF NOT EXISTS deliveries (
    id               SERIAL PRIMARY KEY,
    vendor_id        INTEGER NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
    quote_id         INTEGER REFERENCES quotes(id) ON DELETE SET NULL,
    po_number        VARCHAR(50) NOT NULL UNIQUE,
    order_date       DATE NOT NULL,
    promised_date    DATE NOT NULL,
    delivered_date   DATE,                       -- NULL while still open
    units_ordered    INTEGER NOT NULL CHECK (units_ordered > 0),
    units_defective  INTEGER NOT NULL DEFAULT 0 CHECK (units_defective >= 0),
    notes            TEXT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT deliveries_promise_after_order CHECK (promised_date >= order_date),
    CONSTRAINT deliveries_defects_le_units CHECK (units_defective <= units_ordered)
);

CREATE INDEX IF NOT EXISTS idx_deliveries_vendor ON deliveries(vendor_id);

-- One row per vendor with its historical KPIs. Only completed deliveries count.
CREATE OR REPLACE VIEW vendor_performance AS
SELECT
    v.id AS vendor_id,
    v.vendor_name,
    COUNT(d.id) FILTER (WHERE d.delivered_date IS NOT NULL)                       AS deliveries,
    ROUND(AVG(CASE WHEN d.delivered_date <= d.promised_date THEN 1.0 ELSE 0.0 END)
          FILTER (WHERE d.delivered_date IS NOT NULL), 4)                         AS on_time_rate,
    ROUND(AVG(GREATEST(d.delivered_date - d.promised_date, 0))
          FILTER (WHERE d.delivered_date IS NOT NULL), 2)                         AS avg_delay_days,
    ROUND(SUM(d.units_defective) FILTER (WHERE d.delivered_date IS NOT NULL)::numeric
          / NULLIF(SUM(d.units_ordered) FILTER (WHERE d.delivered_date IS NOT NULL), 0), 4)
                                                                                  AS defect_rate
FROM vendors v
LEFT JOIN deliveries d ON d.vendor_id = v.id
GROUP BY v.id, v.vendor_name;

-- Ranking profiles get a weight for the new criterion.
ALTER TABLE ranking_profiles
    ADD COLUMN IF NOT EXISTS reliability_weight NUMERIC(5,2) NOT NULL DEFAULT 20
    CHECK (reliability_weight >= 0);

UPDATE ranking_profiles SET price_weight = 40, lead_time_weight = 20, payment_terms_weight = 15,
                            validity_weight = 5, reliability_weight = 20 WHERE name = 'Balanced';
UPDATE ranking_profiles SET reliability_weight = 10 WHERE name IN ('Cost saver', 'Cash flow');
UPDATE ranking_profiles SET reliability_weight = 25 WHERE name = 'Urgent delivery';
INSERT INTO ranking_profiles (name, description, price_weight, lead_time_weight,
                              payment_terms_weight, validity_weight, reliability_weight)
VALUES ('Quality first', 'Proven on-time, low-defect suppliers', 25, 10, 10, 5, 50)
ON CONFLICT (name) DO NOTHING;
