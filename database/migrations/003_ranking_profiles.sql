-- 003: saved ranking weight presets ("profiles") chosen on the dashboard
CREATE TABLE IF NOT EXISTS ranking_profiles (
    id                    SERIAL PRIMARY KEY,
    name                  VARCHAR(60) NOT NULL UNIQUE,
    description           VARCHAR(200),
    price_weight          NUMERIC(5,2) NOT NULL DEFAULT 45 CHECK (price_weight >= 0),
    lead_time_weight      NUMERIC(5,2) NOT NULL DEFAULT 25 CHECK (lead_time_weight >= 0),
    payment_terms_weight  NUMERIC(5,2) NOT NULL DEFAULT 20 CHECK (payment_terms_weight >= 0),
    validity_weight       NUMERIC(5,2) NOT NULL DEFAULT 10 CHECK (validity_weight >= 0),
    created_at            TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ranking_profiles_not_all_zero CHECK (
        price_weight + lead_time_weight + payment_terms_weight + validity_weight > 0)
);

INSERT INTO ranking_profiles (name, description, price_weight, lead_time_weight, payment_terms_weight, validity_weight) VALUES
    ('Balanced',        'Default weights',                         45, 25, 20, 10),
    ('Cost saver',      'Lowest price matters most',               70, 10, 15,  5),
    ('Urgent delivery', 'Fast delivery for an urgent client order', 25, 60, 10,  5),
    ('Cash flow',       'Prefer long credit periods',              35, 15, 45,  5)
ON CONFLICT (name) DO NOTHING;
