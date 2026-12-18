-- Demo vendors and quotes for the dashboard (safe to run more than once).
-- Values are deliberately written in mixed formats, the way vendors send them.
INSERT INTO vendors (vendor_name, contact_email, phone, address, gst_number)
SELECT v.* FROM (VALUES
    ('TechNova Distributors',    'sales@technova.example',      '9876500001', 'Bengaluru', '29AAFCT4567K1Z3'),
    ('Bharat IT Hardware',       'quotes@bharatit.example',     '9876500002', 'Chennai',   '33BHRTI5678K1Z2'),
    ('Orion Systems Pvt Ltd',    'sales@orionsys.example',      '9876500003', 'Mumbai',    '27ORNSY9012M1Z8'),
    ('Nova Industrial Supplies', 'info@novaindustrial.example', '9876500004', 'Hyderabad', '36NOVAI3456P1Z1'),
    ('Sigma Networks',           'sales@sigmanet.example',      '9876500005', 'Delhi',     '07SIGMN7890Q1Z4'),
    -- the two vendors from the Sprint 1 seed, kept so demos match the sprint reports
    ('ABC Technologies',         'abc@example.com',             '9876543210', 'Bangalore', '29ABCDE1234F1Z5'),
    ('XYZ Systems',              'xyz@example.com',             '9123456780', 'Mysore',    '29XYZDE5678G1Z2')
) AS v(vendor_name, contact_email, phone, address, gst_number)
WHERE NOT EXISTS (SELECT 1 FROM vendors x WHERE LOWER(x.vendor_name) = LOWER(v.vendor_name));

INSERT INTO quotes (vendor_id, quote_number, quote_date, total_amount, payment_terms, lead_time_days, validity_days)
SELECT ven.id, q.quote_number, q.quote_date::date, q.total_amount, q.payment_terms, q.lead_time_days, q.validity_days
FROM (VALUES
    ('TechNova Distributors',    'Q-1001', '2026-08-03', 120000.00, 'Net-30',  15, 30),
    ('TechNova Distributors',    'Q-1002', '2026-08-06',  98500.00, 'Net-45',  21, 45),
    ('Bharat IT Hardware',       'Q-2001', '2026-08-04',  95000.00, 'Net-30',  10, 60),
    ('Bharat IT Hardware',       'Q-2002', '2026-08-08', 134000.00, 'Advance',  7, 30),
    ('Orion Systems Pvt Ltd',    'Q-3001', '2026-08-05', 110250.00, 'Net-45',  18, 45),
    ('Orion Systems Pvt Ltd',    'Q-3002', '2026-08-09',  87500.00, 'Net-30',  30, 30),
    ('Nova Industrial Supplies', 'Q-4001', '2026-08-05', 142000.00, 'Net-45',  12, 60),
    ('Nova Industrial Supplies', 'Q-4002', '2026-08-10', 105000.00, 'Advance',  9, 15),
    ('Sigma Networks',           'Q-5001', '2026-08-07',  76500.00, 'Net-30',  25, 30),
    ('Sigma Networks',           'Q-5002', '2026-08-11', 118750.00, 'Net-45',  14, 45),
    ('ABC Technologies',         'Q-001',  '2026-09-06',  85000.00, 'Net-30',   7, 30),
    ('ABC Technologies',         'Q-002',  '2026-09-06',  82000.00, 'Net-15',  10, 30),
    ('ABC Technologies',         'Q-100',  '2026-09-18',  50000.00, 'Net 30',  14, 30),
    ('XYZ Systems',              'Q-003',  '2026-09-06',  87500.00, 'Net-30',   5, 45)
) AS q(vendor_name, quote_number, quote_date, total_amount, payment_terms, lead_time_days, validity_days)
JOIN vendors ven ON LOWER(ven.vendor_name) = LOWER(q.vendor_name)
WHERE NOT EXISTS (
    SELECT 1 FROM quotes x WHERE x.vendor_id = ven.id AND UPPER(x.quote_number) = q.quote_number
);
