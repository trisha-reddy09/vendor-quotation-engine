-- Demo delivery history (safe to run more than once: po_number is unique).
-- Profiles: XYZ & Bharat reliable, ABC mostly fine, Sigma often late,
-- Nova on time but high defects, Orion and TechNova average.
INSERT INTO deliveries (vendor_id, po_number, order_date, promised_date, delivered_date, units_ordered, units_defective, notes)
SELECT v.id, d.po, d.ordered::date, d.promised::date, d.delivered::date, d.units, d.defects, d.notes
FROM (VALUES
    ('ABC Technologies',         'PO-2601', '2026-01-10', '2026-01-24', '2026-01-23',  40, 0, NULL),
    ('ABC Technologies',         'PO-2602', '2026-02-14', '2026-02-28', '2026-03-03',  25, 1, 'Courier delay'),
    ('ABC Technologies',         'PO-2603', '2026-04-02', '2026-04-16', '2026-04-15',  60, 1, NULL),
    ('ABC Technologies',         'PO-2604', '2026-06-11', '2026-06-25', '2026-06-25',  30, 0, NULL),
    ('XYZ Systems',              'PO-2611', '2026-01-20', '2026-01-27', '2026-01-26',  20, 0, NULL),
    ('XYZ Systems',              'PO-2612', '2026-03-09', '2026-03-16', '2026-03-16',  35, 0, NULL),
    ('XYZ Systems',              'PO-2613', '2026-05-18', '2026-05-25', '2026-05-24',  50, 1, NULL),
    ('Bharat IT Hardware',       'PO-2621', '2026-01-05', '2026-01-15', '2026-01-14', 100, 1, NULL),
    ('Bharat IT Hardware',       'PO-2622', '2026-02-20', '2026-03-02', '2026-03-02',  80, 0, NULL),
    ('Bharat IT Hardware',       'PO-2623', '2026-04-22', '2026-05-02', '2026-05-01',  60, 0, NULL),
    ('Bharat IT Hardware',       'PO-2624', '2026-07-01', '2026-07-11', '2026-07-12',  45, 0, 'One day late'),
    ('Sigma Networks',           'PO-2631', '2026-01-12', '2026-02-06', '2026-02-19',  30, 1, 'Stock shortage'),
    ('Sigma Networks',           'PO-2632', '2026-03-03', '2026-03-28', '2026-04-08',  40, 0, 'Late dispatch'),
    ('Sigma Networks',           'PO-2633', '2026-05-07', '2026-06-01', '2026-06-01',  25, 0, NULL),
    ('Sigma Networks',           'PO-2634', '2026-06-15', '2026-07-10', '2026-07-21',  50, 2, 'Customs hold'),
    ('Nova Industrial Supplies', 'PO-2641', '2026-02-02', '2026-02-14', '2026-02-13',  50, 4, 'Damaged in transit'),
    ('Nova Industrial Supplies', 'PO-2642', '2026-04-10', '2026-04-22', '2026-04-21',  40, 3, 'DOA units'),
    ('Nova Industrial Supplies', 'PO-2643', '2026-06-20', '2026-07-02', '2026-07-02',  60, 5, 'Wrong model shipped'),
    ('Orion Systems Pvt Ltd',    'PO-2651', '2026-01-25', '2026-02-12', '2026-02-15',  30, 1, NULL),
    ('Orion Systems Pvt Ltd',    'PO-2652', '2026-03-30', '2026-04-17', '2026-04-17',  45, 1, NULL),
    ('Orion Systems Pvt Ltd',    'PO-2653', '2026-06-02', '2026-06-20', '2026-06-24',  20, 0, NULL),
    ('TechNova Distributors',    'PO-2661', '2026-02-08', '2026-02-23', '2026-02-23',  70, 2, NULL),
    ('TechNova Distributors',    'PO-2662', '2026-05-12', '2026-05-27', '2026-05-30',  40, 1, NULL),
    ('TechNova Distributors',    'PO-2663', '2026-07-20', '2026-08-04', NULL,          35, 0, 'In transit')
) AS d(vendor_name, po, ordered, promised, delivered, units, defects, notes)
JOIN vendors v ON LOWER(v.vendor_name) = LOWER(d.vendor_name)
ON CONFLICT (tenant_id, po_number) DO NOTHING;
