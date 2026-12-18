-- 002: deleting a vendor from the dashboard should also remove its quotes,
-- otherwise the foreign key blocks the delete with a 500 error.
ALTER TABLE quotes DROP CONSTRAINT IF EXISTS fk_quotes_vendor;
ALTER TABLE quotes
    ADD CONSTRAINT fk_quotes_vendor
    FOREIGN KEY (vendor_id) REFERENCES vendors(id) ON DELETE CASCADE;
