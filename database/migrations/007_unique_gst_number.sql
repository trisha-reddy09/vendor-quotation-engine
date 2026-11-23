-- 007: a GSTIN identifies exactly one business, so it must be unique.
-- The Sprint 4 demo data had accidentally reused ABC Technologies' GSTIN for TechNova,
-- which made AI extraction match TechNova's PDF to the wrong vendor.
UPDATE vendors SET gst_number = '29AAFCT4567K1Z3'
WHERE vendor_name = 'TechNova Distributors' AND gst_number = '29ABCDE1234F1Z5';

CREATE UNIQUE INDEX IF NOT EXISTS uq_vendors_gst_number
    ON vendors (UPPER(gst_number)) WHERE gst_number IS NOT NULL;
