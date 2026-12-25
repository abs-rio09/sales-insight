-- SI-06: admission-controlled, tenant-scoped staging of validated sales rows.
-- Apply as migration administrator after 202612130002. Browser roles get nothing.
-- Expected outcomes return {"status": ...}; only broken identity/state raises.
BEGIN;
CREATE ROLE si_import NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT si_import TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;
GRANT USAGE ON SCHEMA app_private, stage_private, ops_private TO si_import;

SET LOCAL ROLE si_owner;
-- NULL means the supplied text already equalled its normalized form.
ALTER TABLE app_private.sales
    ADD COLUMN source_product_name text CHECK (length(source_product_name) <= 4096),
    ADD COLUMN source_sku text CHECK (length(source_sku) <= 4096);
ALTER TABLE stage_private.staged_sales
    ADD COLUMN source_product_name text CHECK (length(source_product_name) <= 4096),
    ADD COLUMN source_sku text CHECK (length(source_sku) <= 4096);
ALTER TABLE app_private.imports
    ADD COLUMN filename text NOT NULL DEFAULT 'upload.csv'
        CHECK (length(filename) BETWEEN 1 AND 120 AND filename !~ '[[:cntrl:]]'),
    ADD COLUMN stage_bytes bigint NOT NULL DEFAULT 0 CHECK (stage_bytes >= 0),
    ADD COLUMN first_date date,
    ADD COLUMN last_date date,
    ADD COLUMN net_bdt numeric CHECK (net_bdt >= 0),
    ADD COLUMN committed_at timestamptz,
    ADD CHECK (first_date <= last_date);
CREATE INDEX imports_history ON app_private.imports (business_id, created_at DESC, id);
CREATE TABLE ops_private.import_admissions (
    business_id uuid NOT NULL REFERENCES app_private.businesses(id),
    day date NOT NULL,
    attempts integer NOT NULL CHECK (attempts BETWEEN 1 AND 20),
    PRIMARY KEY (business_id, day)
);
ALTER TABLE ops_private.import_admissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE ops_private.import_admissions FORCE ROW LEVEL SECURITY;
RESET ROLE;

GRANT SELECT (id, owner_id, status) ON app_private.businesses TO si_import;
GRANT SELECT, INSERT, UPDATE ON app_private.imports, ops_private.import_admissions TO si_import;
GRANT DELETE ON app_private.imports TO si_import;
GRANT SELECT ON app_private.orders, app_private.sales TO si_import;
GRANT SELECT, INSERT, DELETE ON stage_private.staged_sales TO si_import;

CREATE POLICY import_workspace ON app_private.businesses FOR SELECT TO si_import USING (
    owner_id::text = nullif(current_setting('app.user_id', true), '') AND status = 'active'
);
-- owner_id is unique, so the scalar subquery is evaluated once per statement.
DO $policies$
DECLARE target text;
BEGIN
    FOREACH target IN ARRAY ARRAY['app_private.imports','app_private.orders','app_private.sales',
        'stage_private.staged_sales','ops_private.import_admissions']
    LOOP
        EXECUTE 'CREATE POLICY import_operations ON ' || target || ' FOR ALL TO si_import '
            'USING (business_id = (SELECT b.id FROM app_private.businesses b)) '
            'WITH CHECK (business_id = (SELECT b.id FROM app_private.businesses b))';
    END LOOP;
END
$policies$;

-- Account (share) then workspace (exclusive): the documented lifecycle lock order.
CREATE FUNCTION ops_private.lock_workspace() RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    identity text := nullif(current_setting('app.user_id', true), '');
    actor uuid;
    account_state text;
    workspace_id uuid;
BEGIN
    IF identity IS NULL OR identity !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' THEN
        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;
    actor := identity::uuid;
    SELECT a.state INTO account_state FROM app_private.account_lifecycle a
        WHERE a.user_id = actor FOR SHARE;
    IF account_state IS DISTINCT FROM 'active' OR NOT ops_private.account_eligible(actor) THEN
        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;
    SELECT b.id INTO workspace_id FROM app_private.businesses b
        WHERE b.owner_id = actor AND b.status = 'active' FOR UPDATE;
    IF workspace_id IS NULL THEN
        RAISE EXCEPTION 'WORKSPACE_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;
    RETURN workspace_id;
END;
$$;

-- Caller must hold the workspace lock. Expired stages stop counting toward limits.
CREATE FUNCTION ops_private.expire_own_stages(p_business uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
BEGIN
    DELETE FROM stage_private.staged_sales s USING app_private.imports i
        WHERE i.business_id = p_business AND i.status = 'validated' AND i.expires_at <= now()
          AND s.business_id = i.business_id AND s.import_id = i.id;
    UPDATE app_private.imports SET status = 'failed', stage_bytes = 0, filename = 'expired'
        WHERE business_id = p_business AND status = 'validated' AND expires_at <= now();
END;
$$;

-- Runs before the body is read. Every admitted attempt counts, valid or not.
CREATE FUNCTION ops_private.admit_sales_import() RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    business uuid := ops_private.lock_workspace();
    local_day date := (now() AT TIME ZONE 'Asia/Dhaka')::date;
    used integer;
BEGIN
    PERFORM ops_private.expire_own_stages(business);
    SELECT a.attempts INTO used FROM ops_private.import_admissions a
        WHERE a.business_id = business AND a.day = local_day;
    IF used >= 20 THEN RETURN jsonb_build_object('status', 'QUOTA_EXCEEDED'); END IF;
    IF (SELECT count(*) FROM app_private.imports i
        WHERE i.business_id = business AND i.status = 'validated') >= 3 THEN
        RETURN jsonb_build_object('status', 'STAGE_LIMIT');
    END IF;
    IF (SELECT count(*) FROM app_private.sales s WHERE s.business_id = business) >= 100000 THEN
        RETURN jsonb_build_object('status', 'CAPACITY_EXCEEDED');
    END IF;
    INSERT INTO ops_private.import_admissions AS a (business_id, day, attempts)
        VALUES (business, local_day, 1)
        ON CONFLICT (business_id, day) DO UPDATE SET attempts = a.attempts + 1;
    RETURN jsonb_build_object('status', 'OK');
END;
$$;

-- Read-only: lines/orders in a stage that disagree with already committed sales.
CREATE FUNCTION ops_private.stage_conflicts(p_business uuid, p_import uuid) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
    SELECT coalesce(jsonb_agg(jsonb_build_object('row', c.row_number, 'code', c.code)
                              ORDER BY c.row_number, c.code), '[]'::jsonb)
    FROM (
        SELECT t.row_number, 'LINE_ALREADY_IMPORTED' AS code
            FROM stage_private.staged_sales t JOIN app_private.sales s
              ON s.business_id = t.business_id AND s.line_id = t.line_id
            WHERE t.business_id = p_business AND t.import_id = p_import
        UNION ALL
        SELECT t.row_number, 'ORDER_CONFLICT'
            FROM stage_private.staged_sales t JOIN app_private.orders o
              ON o.business_id = t.business_id AND o.order_id = t.order_id
            WHERE t.business_id = p_business AND t.import_id = p_import
              AND (o.order_date <> t.reported_order_date
                   OR o.order_time <> t.reported_order_time)
        ORDER BY 1, 2 LIMIT 20
    ) c;
$$;

CREATE FUNCTION ops_private.stage_sales_import(p_hash text, p_filename text, p_rows jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    business uuid := ops_private.lock_workspace();
    existing uuid;
    new_import uuid;
    total integer;
    bytes bigint;
    conflicts jsonb;
BEGIN
    IF p_hash IS NULL OR p_hash !~ '^[0-9a-f]{64}$' OR p_rows IS NULL
       OR jsonb_typeof(p_rows) <> 'array'
       OR jsonb_array_length(p_rows) NOT BETWEEN 1 AND 10000 THEN
        RAISE EXCEPTION 'INVALID_STAGE' USING ERRCODE = '22023';
    END IF;
    PERFORM ops_private.expire_own_stages(business);
    SELECT i.id INTO existing FROM app_private.imports i WHERE i.business_id = business
        AND i.kind = 'sales' AND i.content_hash = p_hash AND i.status = 'committed';
    IF existing IS NOT NULL THEN
        RETURN jsonb_build_object('status', 'ALREADY_IMPORTED', 'import_id', existing);
    END IF;
    -- The same content validated again reuses its live stage.
    SELECT i.id INTO existing FROM app_private.imports i WHERE i.business_id = business
        AND i.kind = 'sales' AND i.content_hash = p_hash AND i.status = 'validated' LIMIT 1;
    IF existing IS NOT NULL THEN
        RETURN jsonb_build_object('status', 'OK', 'import_id', existing);
    END IF;
    total := jsonb_array_length(p_rows);
    bytes := octet_length(p_rows::text);
    IF (SELECT count(*) FROM app_private.imports i
        WHERE i.business_id = business AND i.status = 'validated') >= 3
       OR (SELECT coalesce(sum(i.stage_bytes), 0) FROM app_private.imports i
           WHERE i.business_id = business AND i.status = 'validated') + bytes > 15 * 1024 * 1024 THEN
        RETURN jsonb_build_object('status', 'STAGE_LIMIT');
    END IF;
    IF (SELECT count(*) FROM app_private.sales s WHERE s.business_id = business) + total > 100000 THEN
        RETURN jsonb_build_object('status', 'CAPACITY_EXCEEDED');
    END IF;

    INSERT INTO app_private.imports (business_id, kind, content_hash, row_count, filename, stage_bytes)
        VALUES (business, 'sales', p_hash, total, p_filename, bytes) RETURNING id INTO new_import;
    INSERT INTO stage_private.staged_sales (business_id, import_id, row_number, order_id, line_id,
        reported_order_date, reported_order_time, product_name, product_key, sku, quantity,
        unit_price, discount_amount, source_product_name, source_sku)
        SELECT business, new_import, r.row_number, r.order_id, r.line_id, r.order_date, r.order_time,
            r.product_name, r.product_key, r.sku, r.quantity, r.unit_price, r.discount_amount,
            r.source_product_name, r.source_sku
        FROM jsonb_to_recordset(p_rows) AS r(row_number integer, order_id text, line_id text,
            order_date date, order_time time, product_name text, product_key text, sku text,
            quantity integer, unit_price numeric, discount_amount numeric,
            source_product_name text, source_sku text);
    conflicts := ops_private.stage_conflicts(business, new_import);
    IF conflicts <> '[]'::jsonb THEN
        DELETE FROM stage_private.staged_sales WHERE business_id = business AND import_id = new_import;
        DELETE FROM app_private.imports WHERE id = new_import;
        RETURN jsonb_build_object('status', 'CONFLICT', 'conflicts', conflicts);
    END IF;
    UPDATE app_private.imports i SET first_date = t.first_date, last_date = t.last_date, net_bdt = t.net
        FROM (SELECT min(s.reported_order_date) AS first_date, max(s.reported_order_date) AS last_date,
                     sum(s.quantity * s.unit_price - s.discount_amount) AS net
              FROM stage_private.staged_sales s
              WHERE s.business_id = business AND s.import_id = new_import) t
        WHERE i.id = new_import;
    RETURN jsonb_build_object('status', 'OK', 'import_id', new_import);
END;
$$;

GRANT CREATE ON SCHEMA ops_private TO si_onboard, si_import;
ALTER FUNCTION ops_private.lock_workspace() OWNER TO si_onboard;
ALTER FUNCTION ops_private.expire_own_stages(uuid) OWNER TO si_import;
ALTER FUNCTION ops_private.admit_sales_import() OWNER TO si_import;
ALTER FUNCTION ops_private.stage_conflicts(uuid, uuid) OWNER TO si_import;
ALTER FUNCTION ops_private.stage_sales_import(text, text, jsonb) OWNER TO si_import;
REVOKE CREATE ON SCHEMA ops_private FROM si_onboard, si_import;
REVOKE ALL ON FUNCTION ops_private.lock_workspace(), ops_private.expire_own_stages(uuid),
    ops_private.admit_sales_import(), ops_private.stage_conflicts(uuid, uuid),
    ops_private.stage_sales_import(text, text, jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION ops_private.lock_workspace() TO si_import;
GRANT EXECUTE ON FUNCTION ops_private.admit_sales_import(),
    ops_private.stage_sales_import(text, text, jsonb) TO si_api;
COMMIT;
