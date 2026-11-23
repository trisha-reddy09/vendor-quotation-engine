-- Demo RFQs (safe to re-run). The demo quotes from demo_data.sql are attached
-- to the RFQ they answer, so each RFQ compares like-for-like quotations.
INSERT INTO rfqs (rfq_number, title, description, status, due_date) VALUES
    ('RFQ-2026-014', 'Business laptops with docking stations',
     'Core i7 / 16 GB / 512 GB SSD, 3-year onsite warranty, USB-C docks', 'open', '2026-08-14'),
    ('RFQ-2026-015', 'Managed network switches for branch office',
     '24-port gigabit PoE managed switches with rack kits', 'open', '2026-08-16')
ON CONFLICT (tenant_id, rfq_number) DO NOTHING;

INSERT INTO rfq_items (rfq_id, description, quantity, unit, target_price)
SELECT r.id, i.description, i.qty, i.unit, i.target
FROM (VALUES
    ('RFQ-2026-014', 'Business laptop i7/16GB/512GB, 3-yr onsite warranty', 2, 'nos', 52000.00),
    ('RFQ-2026-014', 'USB-C docking station',                               2, 'nos',  6500.00),
    ('RFQ-2026-015', '24-port gigabit PoE managed switch',   4, 'nos', 21000.00),
    ('RFQ-2026-015', '19-inch rack mounting kit',            4, 'set',  1500.00)
) AS i(rfq_number, description, qty, unit, target)
JOIN rfqs r ON r.rfq_number = i.rfq_number
WHERE NOT EXISTS (SELECT 1 FROM rfq_items x WHERE x.rfq_id = r.id AND x.description = i.description);

INSERT INTO rfq_invitations (rfq_id, vendor_id)
SELECT r.id, v.id FROM rfqs r CROSS JOIN vendors v
WHERE r.rfq_number IN ('RFQ-2026-014', 'RFQ-2026-015')
  AND v.vendor_name IN ('TechNova Distributors', 'Bharat IT Hardware', 'Orion Systems Pvt Ltd',
                        'Nova Industrial Supplies', 'Sigma Networks')
ON CONFLICT DO NOTHING;

UPDATE quotes q SET rfq_id = r.id
FROM rfqs r
WHERE q.rfq_id IS NULL
  AND ((r.rfq_number = 'RFQ-2026-014' AND q.quote_number IN ('Q-1001', 'Q-2002', 'Q-3001', 'Q-4001', 'Q-5002'))
    OR (r.rfq_number = 'RFQ-2026-015' AND q.quote_number IN ('Q-1002', 'Q-2001', 'Q-3002', 'Q-4002', 'Q-5001')));

-- RFQ answered by the sample vendor PDFs in data/sample_pdfs (Sprints 9-10)
INSERT INTO rfqs (rfq_number, title, description, status, due_date) VALUES
    ('RFQ-2026-017', 'Rugged tablets for warehouse',
     '10-inch IP67 Android tablets with vehicle mounts for forklift drivers', 'open', '2026-09-30')
ON CONFLICT (tenant_id, rfq_number) DO NOTHING;

INSERT INTO rfq_items (rfq_id, description, quantity, unit, target_price)
SELECT r.id, i.description, i.qty, 'nos', i.target
FROM (VALUES ('Rugged 10-inch Android tablet, IP67', 8, 11500.00),
             ('Vehicle mount kit',                   8,  1000.00)) AS i(description, qty, target)
JOIN rfqs r ON r.rfq_number = 'RFQ-2026-017'
WHERE NOT EXISTS (SELECT 1 FROM rfq_items x WHERE x.rfq_id = r.id AND x.description = i.description);

INSERT INTO rfq_invitations (rfq_id, vendor_id)
SELECT r.id, v.id FROM rfqs r CROSS JOIN vendors v
WHERE r.rfq_number = 'RFQ-2026-017'
  AND v.vendor_name IN ('TechNova Distributors', 'Orion Systems Pvt Ltd', 'Sigma Networks')
ON CONFLICT DO NOTHING;
