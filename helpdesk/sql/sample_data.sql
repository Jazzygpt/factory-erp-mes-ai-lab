-- Invented data for the demo database only. server/setup.ts refuses to run this where real work orders exist.
BEGIN;
TRUNCATE helpdesk.drafts, helpdesk.fact_packs, helpdesk.questions, helpdesk.question_groups, helpdesk.supplier_orders,
    public.machine_samples, public.machine_active_order, public.work_order_progress, public.erp_production_batches,
    public.erp_production_baselines, public.mes_unit_serials, public.work_orders, shared.proposals, shared.investigations RESTART IDENTITY CASCADE;

INSERT INTO work_orders (work_order_id, product, machine_id, target_quantity, status, created_at) VALUES
    ('SAMPLE-WO-101', 'Seat bracket',      'PRESS-01',    1200, 'IN_PROGRESS', now() - interval '3 days'),
    ('SAMPLE-WO-102', 'Door hinge plate',  'PRESS-02',     800, 'IN_PROGRESS', now() - interval '2 days'),
    ('SAMPLE-WO-103', 'Battery tray rail', 'WELD-01',      400, 'IN_PROGRESS', now() - interval '1 day'),
    ('SAMPLE-WO-104', 'Bumper mount',      'ASSEMBLY-01',  600, 'COMPLETED',   now() - interval '5 days');
INSERT INTO machine_active_order VALUES
    ('PRESS-01', 'SAMPLE-WO-101'), ('PRESS-02', 'SAMPLE-WO-102'), ('WELD-01', 'SAMPLE-WO-103');
INSERT INTO work_order_progress VALUES
    ('SAMPLE-WO-101', 400, 6, 0, 0, now() - interval '9 hours', now()),
    ('SAMPLE-WO-102', 310, 5, 0, 0, now() - interval '9 hours', now()),
    ('SAMPLE-WO-103',  60, 4, 0, 0, now() - interval '9 hours', now()),
    ('SAMPLE-WO-104', 600, 8, 600, 8, now() - interval '1 day', now() - interval '1 day');

-- One reading a minute for eight hours. The existing MES trigger turns these into work-order progress.
-- PRESS-01 runs well. PRESS-02 stopped 47 minutes ago. WELD-01 makes too many rejects and stopped once for 25 minutes.
INSERT INTO machine_samples (machine_id, sample_time, machine_status, produced, good_parts, rejected, temperature_c, cycle_time_s, vibration_mm_s, source_protocol)
SELECT m, now() - make_interval(mins => 480 - i),
       CASE WHEN (m = 'PRESS-02' AND i > 433) OR (m = 'WELD-01' AND i BETWEEN 200 AND 224) THEN 'STOPPED' ELSE 'RUNNING' END,
       g + r, g, r, 41.5, 40, 1.8, 'SAMPLE'
FROM generate_series(0, 480) i
CROSS JOIN LATERAL (VALUES
    ('PRESS-01', floor(i * 1.25)::int, floor(i / 80.0)::int),
    ('PRESS-02', floor(least(i, 433) * 0.75)::int, floor(least(i, 433) / 90.0)::int),
    ('WELD-01', floor((i - greatest(0, least(i, 224) - 199)) * 0.4)::int, floor((i - greatest(0, least(i, 224) - 199)) * 0.04)::int)
) v(m, g, r) ORDER BY i, m;

INSERT INTO erp_production_batches (batch_id, work_order_id, quantity, mes_good_start, mes_good_end, status, erp_stock_entry, posted_at) VALUES
    ('SAMPLE-B-1', 'SAMPLE-WO-101', 950, 0, 950, 'POSTED', 'SAMPLE-STE-1', now() - interval '1 hour'),
    ('SAMPLE-B-2', 'SAMPLE-WO-102', 310, 0, 310, 'POSTED', 'SAMPLE-STE-2', now() - interval '9 hours'),
    ('SAMPLE-B-3', 'SAMPLE-WO-103', 220, 0, 220, 'POSTED', 'SAMPLE-STE-3', now() - interval '1 hour'),
    ('SAMPLE-B-4', 'SAMPLE-WO-104', 600, 0, 600, 'POSTED', 'SAMPLE-STE-4', now() - interval '1 day');
INSERT INTO mes_unit_serials (serial_number, batch_id, work_order_id, erp_stock_entry) VALUES
    ('SAMPLE-PART-000001', 'SAMPLE-B-2', 'SAMPLE-WO-102', 'SAMPLE-STE-2');
-- An invented example, so the Investigations screen has something to decide. In the lab, Claude saves these.
INSERT INTO shared.investigations (about_type, about_id, suggested_cause, reasoning, evidence, suggested_by) VALUES
    ('work_order', 'SAMPLE-WO-102', 'BATCHES_NOT_CREATED', '634 good parts were counted, and 310 are in a batch. No batch was made for the other 324, so ERP never heard about them.',
     '{"MES_PRODUCTION": {"good": 634, "good_parts_not_in_any_batch": 324}, "MES_BATCHES": {"count": 1, "total_quantity": 310}}', 'SAMPLE');
INSERT INTO shared.proposals (investigation_id, action) VALUES (1, 'Find out why no batch was created after the first 310 parts, before anything is posted.');
INSERT INTO helpdesk.supplier_orders VALUES
    ('SAMPLE-PO-501', 'Example Steel Ltd',     'Steel blank 2 mm', 'SAMPLE-WO-102', 500, 200, current_date - 4),
    ('SAMPLE-PO-502', 'Example Fasteners Ltd', 'M8 weld nut',      'SAMPLE-WO-103', 1600, 0, current_date + 3),
    ('SAMPLE-PO-503', 'Example Coatings Ltd',  'E-coat service',   'SAMPLE-WO-101', 1200, 1200, current_date - 6);

INSERT INTO helpdesk.question_groups (title, words) VALUES ('How do I record scrap?', '{record,scrap}');
INSERT INTO helpdesk.questions (asked_at, text, topic, work_order_id, group_id, outcome) VALUES
    (now() - interval '3 days', 'How do I record scrap?', 'OTHER', NULL, 1, 'NEEDS_PERSON'),
    (now() - interval '2 days', 'how to record my scrap', 'OTHER', NULL, 1, 'NEEDS_PERSON'),
    (now() - interval '5 hours', 'Where do I record scrap?', 'OTHER', NULL, 1, 'NEEDS_PERSON'),
    (now() - interval '4 hours', 'Where is order 101?', 'STATUS', 'SAMPLE-WO-101', NULL, 'LIVE_DATA'),
    (now() - interval '2 hours', 'Is the material here for 102?', 'MATERIAL', 'SAMPLE-WO-102', NULL, 'LIVE_DATA');
COMMIT;
