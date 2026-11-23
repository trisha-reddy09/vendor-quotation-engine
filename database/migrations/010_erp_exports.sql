-- 010: purchase orders handed off to the main ERP (one per awarded RFQ)
CREATE TABLE IF NOT EXISTS erp_exports (
    id            SERIAL PRIMARY KEY,
    tenant_id     INTEGER NOT NULL DEFAULT NULLIF(current_setting('app.tenant_id', true), '')::int
                  REFERENCES tenants(id) ON DELETE CASCADE,
    rfq_id        INTEGER NOT NULL REFERENCES rfqs(id) ON DELETE CASCADE,
    quote_id      INTEGER NOT NULL REFERENCES quotes(id) ON DELETE CASCADE,
    po_number     VARCHAR(40) NOT NULL,
    payload       JSONB NOT NULL,              -- exactly what the ERP receives
    status        VARCHAR(20) NOT NULL DEFAULT 'ready' CHECK (status IN ('ready', 'delivered', 'failed')),
    delivery_note TEXT,                        -- webhook response or error
    exported_by   INTEGER REFERENCES users(id) ON DELETE SET NULL,
    exported_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_erp_exports_rfq ON erp_exports (tenant_id, rfq_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_erp_exports_po ON erp_exports (tenant_id, po_number);

ALTER TABLE erp_exports ENABLE ROW LEVEL SECURITY;
ALTER TABLE erp_exports FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS tenant_isolation ON erp_exports;
CREATE POLICY tenant_isolation ON erp_exports
    USING (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int)
    WITH CHECK (tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::int);
GRANT SELECT, INSERT, UPDATE, DELETE ON erp_exports TO vqe_app;
GRANT USAGE, SELECT ON SEQUENCE erp_exports_id_seq TO vqe_app;
