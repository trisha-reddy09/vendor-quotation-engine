-- 009: multi-tenant SaaS - subscription plans, tenants, and row-level security.
--
-- Every business table gets tenant_id. PostgreSQL Row-Level Security (RLS) then
-- filters every SELECT/INSERT/UPDATE/DELETE to the tenant stored in the session
-- setting app.tenant_id, so one subscriber can never read another's data even if
-- an application query forgets a WHERE clause. tenant_id defaults to that same
-- setting, so existing INSERT statements did not need to change.
--
-- RLS is bypassed by superusers, so API requests run as the restricted role
-- vqe_app (SET ROLE vqe_app). Migrations and seeds still run as the owner.

CREATE TABLE IF NOT EXISTS plans (
    code               VARCHAR(20) PRIMARY KEY,
    name               VARCHAR(60) NOT NULL,
    monthly_price_inr  NUMERIC(10,2) NOT NULL,
    max_users          INTEGER,                     -- NULL = unlimited
    features           JSONB NOT NULL
);

INSERT INTO plans (code, name, monthly_price_inr, max_users, features) VALUES
    ('basic',        'Basic',         4999.00,  3,
     '{"ranking": true, "custom_profiles": false, "ai_extraction": false, "analytics": false, "erp_export": false}'),
    ('professional', 'Professional', 14999.00, 10,
     '{"ranking": true, "custom_profiles": true,  "ai_extraction": true,  "analytics": false, "erp_export": false}'),
    ('enterprise',   'Enterprise',   39999.00, NULL,
     '{"ranking": true, "custom_profiles": true,  "ai_extraction": true,  "analytics": true,  "erp_export": true}')
ON CONFLICT (code) DO NOTHING;

CREATE TABLE IF NOT EXISTS tenants (
    id               SERIAL PRIMARY KEY,
    name             VARCHAR(150) NOT NULL,
    slug             VARCHAR(60) NOT NULL UNIQUE,
    plan_code        VARCHAR(20) NOT NULL REFERENCES plans(code),
    status           VARCHAR(20) NOT NULL DEFAULT 'trial' CHECK (status IN ('trial', 'active', 'suspended')),
    trial_ends_at    TIMESTAMP,
    plan_changed_at  TIMESTAMP,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- All data created so far belongs to the first subscriber.
INSERT INTO tenants (id, name, slug, plan_code, status)
VALUES (1, 'Acme Procurement Pvt Ltd', 'acme', 'enterprise', 'active')
ON CONFLICT (id) DO NOTHING;
SELECT setval('tenants_id_seq', GREATEST((SELECT MAX(id) FROM tenants), 1));

DO $$
DECLARE
    t TEXT;
    current_tenant TEXT := 'NULLIF(current_setting(''app.tenant_id'', true), '''')::int';
BEGIN
    FOREACH t IN ARRAY ARRAY['vendors', 'quotes', 'deliveries', 'ranking_profiles', 'rfqs',
                             'rfq_items', 'rfq_invitations', 'extraction_logs', 'users']
    LOOP
        EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS tenant_id INTEGER', t);
        EXECUTE format('UPDATE %I SET tenant_id = 1 WHERE tenant_id IS NULL', t);
        EXECUTE format('ALTER TABLE %I ALTER COLUMN tenant_id SET NOT NULL', t);
        EXECUTE format('ALTER TABLE %I ALTER COLUMN tenant_id SET DEFAULT %s', t, current_tenant);
        EXECUTE format('ALTER TABLE %I DROP CONSTRAINT IF EXISTS %I', t, t || '_tenant_fk');
        EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE',
                       t, t || '_tenant_fk');
        EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON %I (tenant_id)', 'idx_' || t || '_tenant', t);

        -- users is looked up across tenants at login, so it is filtered in the API instead.
        IF t <> 'users' THEN
            EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
            EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
            EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I', t);
            EXECUTE format('CREATE POLICY tenant_isolation ON %I USING (tenant_id = %s) WITH CHECK (tenant_id = %s)',
                           t, current_tenant, current_tenant);
        END IF;
    END LOOP;
END $$;

-- Business keys are unique per tenant, not globally: two subscribers may both have "RFQ-2026-001".
ALTER TABLE rfqs DROP CONSTRAINT IF EXISTS rfqs_rfq_number_key;
CREATE UNIQUE INDEX IF NOT EXISTS uq_rfqs_tenant_number ON rfqs (tenant_id, rfq_number);
ALTER TABLE ranking_profiles DROP CONSTRAINT IF EXISTS ranking_profiles_name_key;
CREATE UNIQUE INDEX IF NOT EXISTS uq_profiles_tenant_name ON ranking_profiles (tenant_id, name);
ALTER TABLE deliveries DROP CONSTRAINT IF EXISTS deliveries_po_number_key;
CREATE UNIQUE INDEX IF NOT EXISTS uq_deliveries_tenant_po ON deliveries (tenant_id, po_number);
DROP INDEX IF EXISTS uq_vendors_gst_number;
CREATE UNIQUE INDEX IF NOT EXISTS uq_vendors_tenant_gst ON vendors (tenant_id, UPPER(gst_number)) WHERE gst_number IS NOT NULL;
DROP INDEX IF EXISTS uq_extraction_saved_file;
CREATE UNIQUE INDEX IF NOT EXISTS uq_extraction_tenant_saved_file
    ON extraction_logs (tenant_id, file_sha256) WHERE status = 'saved';

-- The view must apply the caller's RLS, not its owner's (PostgreSQL 15+).
ALTER VIEW vendor_performance SET (security_invoker = true);

-- Restricted role used by the API for tenant data.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'vqe_app') THEN
        CREATE ROLE vqe_app NOLOGIN;
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO vqe_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vqe_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO vqe_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO vqe_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO vqe_app;
