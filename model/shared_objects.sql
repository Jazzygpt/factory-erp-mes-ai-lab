-- The shared list of factory objects, as database views. model/objects.json explains each one.
-- Adds one new schema. Existing tables are only read, never changed.
-- Safe to run again, and run it again after adding the camera or lidar tables.
-- To undo: DROP SCHEMA shared CASCADE; DROP ROLE shared_ai;
SET client_min_messages = warning;
BEGIN;
CREATE SCHEMA IF NOT EXISTS shared;

-- ---- The two objects that are stored here -------------------------------------------------------
CREATE TABLE IF NOT EXISTS shared.investigations (
    investigation_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    about_type      text NOT NULL CHECK (about_type IN ('work_order', 'robot_task')),
    about_id        text NOT NULL CHECK (btrim(about_id) <> ''),
    suggested_cause text NOT NULL,
    reasoning       text NOT NULL CHECK (length(reasoning) BETWEEN 1 AND 4000),
    evidence        jsonb NOT NULL,
    suggested_by    text NOT NULL CHECK (suggested_by IN ('CLAUDE', 'SAMPLE')),
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS shared.proposals (
    proposal_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    investigation_id bigint NOT NULL REFERENCES shared.investigations,
    action           text NOT NULL CHECK (length(action) BETWEEN 1 AND 1000),
    status           text NOT NULL DEFAULT 'WAITING' CHECK (status IN ('WAITING', 'APPROVED', 'REJECTED')),
    created_at       timestamptz NOT NULL DEFAULT now(),
    decided_by       text,
    decided_at       timestamptz,
    CHECK (CASE WHEN status = 'WAITING' THEN decided_by IS NULL AND decided_at IS NULL
                ELSE coalesce(btrim(decided_by), '') <> '' AND decided_at IS NOT NULL END)
);
CREATE INDEX IF NOT EXISTS investigations_about_idx ON shared.investigations (about_type, about_id);

-- The database refuses to skip a decision, decide twice, or rewrite what was first suggested.
CREATE OR REPLACE FUNCTION shared.keep_investigation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'An investigation cannot be changed. Save a new one'; END $$;
CREATE OR REPLACE TRIGGER keep_investigation BEFORE UPDATE ON shared.investigations
    FOR EACH ROW EXECUTE FUNCTION shared.keep_investigation();

CREATE OR REPLACE FUNCTION shared.proposal_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'WAITING' THEN RAISE EXCEPTION 'A new proposal must wait for a person'; END IF;
    ELSIF OLD.status <> 'WAITING' THEN
        RAISE EXCEPTION 'Proposal % has already been decided', OLD.proposal_id;
    ELSIF (NEW.action, NEW.investigation_id) IS DISTINCT FROM (OLD.action, OLD.investigation_id) THEN
        RAISE EXCEPTION 'The suggested action cannot be changed';
    END IF;
    RETURN NEW;
END $$;
CREATE OR REPLACE TRIGGER proposal_guard BEFORE INSERT OR UPDATE ON shared.proposals
    FOR EACH ROW EXECUTE FUNCTION shared.proposal_guard();

-- ---- Objects read from the MES ------------------------------------------------------------------
CREATE OR REPLACE VIEW shared.work_order AS
SELECT w.work_order_id::text AS id, w.product::text AS product, w.machine_id::text AS machine_id, w.status::text AS status,
       w.target_quantity, coalesce(p.good_quantity, 0) AS good_quantity, coalesce(p.rejected_quantity, 0) AS rejected_quantity,
       p.work_order_id IS NOT NULL AS has_production, p.last_machine_good, p.last_machine_rejected,
       coalesce(b.batches, 0)::int AS batches, coalesce(b.quantity, 0)::int AS batch_quantity,
       coalesce(b.posted, 0)::int AS posted_quantity,
       coalesce(e.mes_good_baseline, 0) AS mes_good_baseline, coalesce(e.erp_manufactured_baseline, 0) AS erp_manufactured_baseline,
       w.created_at, p.updated_at
FROM public.work_orders w
LEFT JOIN public.work_order_progress p USING (work_order_id)
LEFT JOIN public.erp_production_baselines e USING (work_order_id)
LEFT JOIN (SELECT work_order_id, count(*) AS batches, sum(quantity) AS quantity, sum(quantity) FILTER (WHERE status = 'POSTED') AS posted
           FROM public.erp_production_batches GROUP BY 1) b USING (work_order_id);

CREATE OR REPLACE VIEW shared.batch AS
SELECT batch_id::text AS id, work_order_id::text AS work_order_id, quantity, status::text AS status,
       erp_stock_entry::text AS stock_id, created_at, posted_at
FROM public.erp_production_batches;

CREATE OR REPLACE VIEW shared.serial AS
SELECT serial_number AS id, batch_id, work_order_id, erp_stock_entry AS stock_id, created_at FROM public.mes_unit_serials;

CREATE OR REPLACE VIEW shared.machine AS
SELECT m.id, a.work_order_id::text AS active_work_order_id, s.machine_status::text AS status, s.sample_time AS last_signal_at,
       s.good_parts AS good_counter, s.rejected AS rejected_counter, s.source_protocol::text AS signal_source
FROM (SELECT machine_id::text AS id FROM public.work_orders UNION SELECT machine_id::text FROM public.machine_active_order) m
LEFT JOIN public.machine_active_order a ON a.machine_id = m.id
LEFT JOIN LATERAL (SELECT * FROM public.machine_samples x WHERE x.machine_id = m.id ORDER BY x.sample_time DESC LIMIT 1) s ON true;

CREATE OR REPLACE VIEW shared.stock AS
SELECT erp_stock_entry::text AS id, work_order_id::text AS work_order_id, batch_id::text AS batch_id,
       quantity AS mes_quantity, posted_at
FROM public.erp_production_batches WHERE erp_stock_entry IS NOT NULL;

CREATE OR REPLACE VIEW shared.investigation AS
SELECT investigation_id::text AS id, about_type, about_id, suggested_cause, false AS cause_confirmed, reasoning, evidence, suggested_by, created_at
FROM shared.investigations;

CREATE OR REPLACE VIEW shared.proposal AS
SELECT proposal_id::text AS id, investigation_id::text AS investigation_id, action, status, decided_by, decided_at, created_at
FROM shared.proposals;

-- ---- Camera, lidar and simulated robot ----------------------------------------------------------
-- These modules are optional. Until their tables exist, the views are there but empty.
DO $do$
BEGIN
    IF to_regclass('vision.inspection_results') IS NOT NULL THEN
        EXECUTE $v$CREATE OR REPLACE VIEW shared.inspection AS
            SELECT inspection_id::text AS id, work_order AS work_order_id, part_serial AS serial_number, camera_id, outcome,
                   event->>'expected_class' AS looked_for, captured_at, stored_at
            FROM vision.inspection_results$v$;
    ELSE
        CREATE OR REPLACE VIEW shared.inspection AS
            SELECT NULL::text AS id, NULL::text AS work_order_id, NULL::text AS serial_number, NULL::text AS camera_id, NULL::text AS outcome,
                   NULL::text AS looked_for, NULL::timestamptz AS captured_at, NULL::timestamptz AS stored_at WHERE false;
    END IF;

    IF to_regclass('lidar.slot_observations') IS NOT NULL THEN
        -- Only these two scanners look at the demo rack. The MES also holds scans of random practice racks.
        EXECUTE $v$CREATE OR REPLACE VIEW shared.rack_slot AS
            SELECT DISTINCT ON (s.cell_id, o.slot_id) s.cell_id || '/' || o.slot_id AS id, s.cell_id, o.slot_id,
                   o.state AS last_state, s.source_id AS scanned_by, s.scanned_at, s.simulated
            FROM lidar.slot_observations o JOIN lidar.scans s USING (event_id)
            WHERE s.source_id IN ('lidar-demo-rack', 'robot-sim')
            ORDER BY s.cell_id, o.slot_id, s.scanned_at DESC$v$;
    ELSE
        CREATE OR REPLACE VIEW shared.rack_slot AS
            SELECT NULL::text AS id, NULL::text AS cell_id, NULL::text AS slot_id, NULL::text AS last_state, NULL::text AS scanned_by,
                   NULL::timestamptz AS scanned_at, NULL::boolean AS simulated WHERE false;
    END IF;

    IF to_regclass('lidar.rescan_tasks') IS NOT NULL THEN
        EXECUTE $v$CREATE OR REPLACE VIEW shared.robot_task AS
            SELECT task_id::text AS id, cell_id || '/' || slot_id AS rack_slot_id, work_order AS work_order_id, problem,
                   erp_qty AS erp_quantity, first_state, robot_state, status, decided_by, decided_at, conclusion, finished_at
            FROM lidar.rescan_tasks$v$;
    ELSE
        CREATE OR REPLACE VIEW shared.robot_task AS
            SELECT NULL::text AS id, NULL::text AS rack_slot_id, NULL::text AS work_order_id, NULL::text AS problem, NULL::numeric AS erp_quantity,
                   NULL::text AS first_state, NULL::text AS robot_state, NULL::text AS status, NULL::text AS decided_by,
                   NULL::timestamptz AS decided_at, NULL::text AS conclusion, NULL::timestamptz AS finished_at WHERE false;
    END IF;
END $do$;

-- ---- How the objects link. A link is listed only when both ends exist ----------------------------
CREATE OR REPLACE VIEW shared.link AS
SELECT 'work_order' AS from_type, id AS from_id, 'runs_on' AS link, 'machine' AS to_type, machine_id AS to_id FROM shared.work_order
UNION ALL SELECT 'work_order', work_order_id, 'has_batch', 'batch', id FROM shared.batch
UNION ALL SELECT 'batch', s.batch_id, 'contains', 'serial', s.id FROM shared.serial s JOIN shared.batch b ON b.id = s.batch_id
UNION ALL SELECT 'batch', id, 'posted_as', 'stock', stock_id FROM shared.batch WHERE stock_id IS NOT NULL
UNION ALL SELECT 'investigation', i.id, 'about', 'work_order', w.id FROM shared.investigation i JOIN shared.work_order w ON i.about_type = 'work_order' AND w.id = i.about_id
UNION ALL SELECT 'investigation', i.id, 'about', 'robot_task', t.id FROM shared.investigation i JOIN shared.robot_task t ON i.about_type = 'robot_task' AND t.id = i.about_id
UNION ALL SELECT 'investigation', investigation_id, 'suggests', 'proposal', id FROM shared.proposal
UNION ALL SELECT 'inspection', i.id, 'looked_at_order', 'work_order', w.id FROM shared.inspection i JOIN shared.work_order w ON w.id = i.work_order_id
UNION ALL SELECT 'inspection', i.id, 'looked_at_part', 'serial', s.id FROM shared.inspection i JOIN shared.serial s ON s.id = i.serial_number
UNION ALL SELECT 'robot_task', t.id, 'for_order', 'work_order', w.id FROM shared.robot_task t JOIN shared.work_order w ON w.id = t.work_order_id
UNION ALL SELECT 'robot_task', t.id, 'checks', 'rack_slot', r.id FROM shared.robot_task t JOIN shared.rack_slot r ON r.id = t.rack_slot_id;

-- ---- Who may do what ----------------------------------------------------------------------------
-- The AI tools save as shared_ai: it can add a suggestion, and cannot decide, change or delete one.
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'shared_ai') THEN CREATE ROLE shared_ai NOLOGIN; END IF;
END $$;
CREATE OR REPLACE FUNCTION shared.save_finding(p jsonb) RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE inv bigint; prop bigint;
BEGIN
    INSERT INTO shared.investigations (about_type, about_id, suggested_cause, reasoning, evidence, suggested_by)
    VALUES (p->>'about_type', p->>'about_id', p->>'suggested_cause', p->>'reasoning', p->'evidence', 'CLAUDE') RETURNING investigation_id INTO inv;
    INSERT INTO shared.proposals (investigation_id, action) VALUES (inv, p->>'action') RETURNING proposal_id INTO prop;
    RETURN jsonb_build_object('investigation', inv::text, 'proposal', prop::text);
END $$;
GRANT USAGE ON SCHEMA shared TO shared_ai;
GRANT SELECT ON ALL TABLES IN SCHEMA shared TO shared_ai;
GRANT INSERT ON shared.investigations TO shared_ai;
GRANT INSERT (investigation_id, action) ON shared.proposals TO shared_ai;
DO $$ BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'helpdesk_app') THEN
        GRANT USAGE ON SCHEMA shared TO helpdesk_app;
        GRANT SELECT ON ALL TABLES IN SCHEMA shared TO helpdesk_app;
        GRANT UPDATE (status, decided_by, decided_at) ON shared.proposals TO helpdesk_app;
    END IF;
END $$;
COMMIT;
