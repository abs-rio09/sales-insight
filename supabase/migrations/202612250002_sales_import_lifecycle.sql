-- SI-07: atomic confirmation, deletion and expiry of sales imports.
-- Apply as migration administrator after 202612250001.
BEGIN;
-- A separate login for the scheduled sweeper; it can only call one function.
CREATE ROLE si_cleanup LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE ROLE si_sweep NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT si_sweep TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;
GRANT USAGE ON SCHEMA app_private, stage_private, ops_private TO si_sweep;
GRANT USAGE ON SCHEMA ops_private TO si_cleanup;
GRANT SELECT (id, business_id, status, expires_at), UPDATE (status, stage_bytes, filename)
    ON app_private.imports TO si_sweep;
GRANT SELECT (business_id, import_id), DELETE ON stage_private.staged_sales TO si_sweep;
CREATE POLICY sweep_expired ON app_private.imports FOR ALL TO si_sweep
    USING (expires_at <= now()) WITH CHECK (status = 'failed');
CREATE POLICY sweep_expired ON stage_private.staged_sales FOR ALL TO si_sweep
    USING (EXISTS (SELECT 1 FROM app_private.imports i WHERE i.id = import_id
                   AND i.business_id = staged_sales.business_id AND i.status <> 'committed'));

GRANT INSERT, UPDATE, DELETE ON app_private.orders TO si_import;
GRANT INSERT, DELETE ON app_private.sales TO si_import;

CREATE FUNCTION ops_private.commit_sales_import(p_import uuid, p_hash text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    business uuid := ops_private.lock_workspace();
    target app_private.imports%ROWTYPE;
    conflicts jsonb;
    moved integer;
BEGIN
    SELECT * INTO target FROM app_private.imports i
        WHERE i.business_id = business AND i.id = p_import AND i.kind = 'sales' FOR UPDATE;
    IF target.id IS NULL OR target.status IN ('failed', 'deleted') THEN
        RETURN jsonb_build_object('status', 'NOT_FOUND');
    END IF;
    IF target.content_hash IS DISTINCT FROM p_hash THEN
        RETURN jsonb_build_object('status', 'HASH_MISMATCH');
    END IF;
    IF target.status = 'committed' THEN RETURN jsonb_build_object('status', 'OK'); END IF;
    IF target.expires_at <= now() THEN RETURN jsonb_build_object('status', 'EXPIRED'); END IF;
    IF EXISTS (SELECT 1 FROM app_private.imports i WHERE i.business_id = business
        AND i.kind = 'sales' AND i.content_hash = p_hash AND i.status = 'committed') THEN
        RETURN jsonb_build_object('status', 'ALREADY_IMPORTED');
    END IF;
    IF (SELECT count(*) FROM app_private.sales s WHERE s.business_id = business)
        + target.row_count > 100000 THEN
        RETURN jsonb_build_object('status', 'CAPACITY_EXCEEDED');
    END IF;
    -- Another stage may have been confirmed since this one was validated.
    conflicts := ops_private.stage_conflicts(business, p_import);
    IF conflicts <> '[]'::jsonb THEN
        RETURN jsonb_build_object('status', 'CONFLICT', 'conflicts', conflicts);
    END IF;

    INSERT INTO app_private.orders AS o (business_id, order_id, order_date, order_time)
        SELECT business, t.order_id, min(t.reported_order_date), max(t.reported_order_time)
        FROM stage_private.staged_sales t
        WHERE t.business_id = business AND t.import_id = p_import GROUP BY t.order_id
        ON CONFLICT (business_id, order_id) DO UPDATE SET order_time = EXCLUDED.order_time
            WHERE o.order_time IS NULL AND EXCLUDED.order_time IS NOT NULL;
    INSERT INTO app_private.sales (business_id, import_id, order_id, line_id, reported_order_date,
        reported_order_time, product_name, product_key, sku, quantity, unit_price, discount_amount,
        source_product_name, source_sku)
        SELECT t.business_id, t.import_id, t.order_id, t.line_id, t.reported_order_date,
            t.reported_order_time, t.product_name, t.product_key, t.sku, t.quantity, t.unit_price,
            t.discount_amount, t.source_product_name, t.source_sku
        FROM stage_private.staged_sales t WHERE t.business_id = business AND t.import_id = p_import;
    GET DIAGNOSTICS moved = ROW_COUNT;
    IF moved <> target.row_count THEN
        RAISE EXCEPTION 'INCOMPLETE_STAGE' USING ERRCODE = 'XX000';
    END IF;
    DELETE FROM stage_private.staged_sales WHERE business_id = business AND import_id = p_import;
    UPDATE app_private.imports SET status = 'committed', committed_at = now(), stage_bytes = 0
        WHERE id = p_import;
    RETURN jsonb_build_object('status', 'OK');
END;
$$;

-- Discards a pending stage, or removes a committed import and repairs its orders.
CREATE FUNCTION ops_private.delete_sales_import(p_import uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    business uuid := ops_private.lock_workspace();
    current_status text;
    affected text[];
BEGIN
    SELECT i.status INTO current_status FROM app_private.imports i
        WHERE i.business_id = business AND i.id = p_import AND i.kind = 'sales' FOR UPDATE;
    IF current_status IS NULL THEN RETURN jsonb_build_object('status', 'NOT_FOUND'); END IF;
    IF current_status = 'deleted' THEN RETURN jsonb_build_object('status', 'OK'); END IF;
    DELETE FROM stage_private.staged_sales WHERE business_id = business AND import_id = p_import;
    SELECT array_agg(DISTINCT s.order_id::text) INTO affected FROM app_private.sales s
        WHERE s.business_id = business AND s.import_id = p_import;
    DELETE FROM app_private.sales WHERE business_id = business AND import_id = p_import;
    DELETE FROM app_private.orders o WHERE o.business_id = business AND o.order_id = ANY (affected)
        AND NOT EXISTS (SELECT 1 FROM app_private.sales s
                        WHERE s.business_id = o.business_id AND s.order_id = o.order_id);
    -- A remaining line may never have reported the time the deleted line supplied.
    UPDATE app_private.orders o SET order_time = (
            SELECT max(s.reported_order_time) FROM app_private.sales s
            WHERE s.business_id = o.business_id AND s.order_id = o.order_id)
        WHERE o.business_id = business AND o.order_id = ANY (affected);
    -- Keep only a content-free marker: the filename and totals are owner data too.
    UPDATE app_private.imports SET status = 'deleted', stage_bytes = 0, filename = 'deleted',
        first_date = NULL, last_date = NULL, net_bdt = NULL WHERE id = p_import;
    RETURN jsonb_build_object('status', 'OK');
END;
$$;

-- Cross-tenant by design: only expired, unconfirmed stages are visible to its owner role.
CREATE FUNCTION ops_private.sweep_expired_stages() RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
DECLARE
    expired uuid[];
BEGIN
    SELECT array_agg(e.id) INTO expired FROM (
        SELECT i.id FROM app_private.imports i
        WHERE i.status = 'validated' AND i.expires_at <= now()
        ORDER BY i.expires_at LIMIT 100 FOR UPDATE SKIP LOCKED) e;
    IF expired IS NULL THEN RETURN 0; END IF;
    DELETE FROM stage_private.staged_sales WHERE import_id = ANY (expired);
    UPDATE app_private.imports SET status = 'failed', stage_bytes = 0, filename = 'expired' WHERE id = ANY (expired);
    RETURN cardinality(expired);
END;
$$;

GRANT CREATE ON SCHEMA ops_private TO si_import, si_sweep;
ALTER FUNCTION ops_private.commit_sales_import(uuid, text) OWNER TO si_import;
ALTER FUNCTION ops_private.delete_sales_import(uuid) OWNER TO si_import;
ALTER FUNCTION ops_private.sweep_expired_stages() OWNER TO si_sweep;
REVOKE CREATE ON SCHEMA ops_private FROM si_import, si_sweep;
REVOKE ALL ON FUNCTION ops_private.commit_sales_import(uuid, text),
    ops_private.delete_sales_import(uuid), ops_private.sweep_expired_stages()
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION ops_private.commit_sales_import(uuid, text),
    ops_private.delete_sales_import(uuid) TO si_api;
GRANT EXECUTE ON FUNCTION ops_private.sweep_expired_stages() TO si_cleanup;
COMMIT;
