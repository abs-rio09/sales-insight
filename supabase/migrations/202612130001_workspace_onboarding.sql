-- SI-05: narrow onboarding operation. Identity is trusted API context, NOT a credential.
-- Apply as migration administrator. Do not expose ops_private via PostgREST.
BEGIN;
CREATE ROLE si_onboard NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT si_onboard TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;
GRANT USAGE ON SCHEMA app_private, ops_private TO si_onboard;
GRANT USAGE ON SCHEMA ops_private TO si_api;
GRANT SELECT (user_id, state), INSERT (user_id), UPDATE (version)
    ON app_private.account_lifecycle TO si_onboard;
GRANT SELECT (id, owner_id, status), INSERT (owner_id, name), UPDATE (lifecycle_version)
    ON app_private.businesses TO si_onboard;

-- Lock privileges are restricted to version columns; this role cannot change ownership/state.
CREATE POLICY onboard_account_read ON app_private.account_lifecycle FOR SELECT TO si_onboard
    USING (user_id::text = nullif(current_setting('app.user_id', true), ''));
CREATE POLICY onboard_account_insert ON app_private.account_lifecycle FOR INSERT TO si_onboard
    WITH CHECK (user_id::text = nullif(current_setting('app.user_id', true), '') AND state = 'active');
CREATE POLICY onboard_account_lock ON app_private.account_lifecycle FOR UPDATE TO si_onboard
    USING (user_id::text = nullif(current_setting('app.user_id', true), ''))
    WITH CHECK (user_id::text = nullif(current_setting('app.user_id', true), ''));
CREATE POLICY onboard_workspace_read ON app_private.businesses FOR SELECT TO si_onboard
    USING (owner_id::text = nullif(current_setting('app.user_id', true), ''));
CREATE POLICY onboard_workspace_insert ON app_private.businesses FOR INSERT TO si_onboard
    WITH CHECK (owner_id::text = nullif(current_setting('app.user_id', true), '') AND status = 'active');
CREATE POLICY onboard_workspace_lock ON app_private.businesses FOR UPDATE TO si_onboard
    USING (owner_id::text = nullif(current_setting('app.user_id', true), ''))
    WITH CHECK (owner_id::text = nullif(current_setting('app.user_id', true), ''));

-- Supabase enables RLS on auth.users without policies, and its migration role cannot grant access
-- to the auth schema. This lookup therefore stays owned by the migration role. It returns one
-- boolean and only si_onboard may call it.
CREATE FUNCTION ops_private.provider_account_ok(actor uuid) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
    SELECT EXISTS (SELECT 1 FROM auth.users u WHERE u.id = actor
        AND u.email_confirmed_at IS NOT NULL AND u.deleted_at IS NULL
        AND u.is_anonymous IS FALSE
        AND (u.banned_until IS NULL OR u.banned_until <= statement_timestamp()));
$$;
REVOKE ALL ON FUNCTION ops_private.provider_account_ok(uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION ops_private.provider_account_ok(uuid) TO si_onboard;

CREATE FUNCTION ops_private.onboard_workspace(p_name text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $onboard$
DECLARE
    identity text := nullif(current_setting('app.user_id', true), '');
    actor uuid;
    account_state text;
    workspace_id uuid;
    workspace_state text;
BEGIN
    IF identity IS NULL OR identity !~ '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' THEN
        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;
    actor := identity::uuid;
    IF p_name IS NULL OR length(p_name) > 200 OR length(btrim(p_name)) = 0
       OR p_name ~ '[[:cntrl:]]' THEN
        RAISE EXCEPTION 'INVALID_WORKSPACE_NAME' USING ERRCODE = '22023';
    END IF;
    IF NOT ops_private.provider_account_ok(actor) THEN
        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;

    INSERT INTO app_private.account_lifecycle (user_id) VALUES (actor)
        ON CONFLICT (user_id) DO NOTHING;
    SELECT a.state INTO account_state FROM app_private.account_lifecycle a
        WHERE a.user_id = actor FOR UPDATE;
    IF account_state IS DISTINCT FROM 'active' OR NOT ops_private.provider_account_ok(actor) THEN
        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;

    -- Account lock serializes concurrent onboarding and lifecycle changes.
    INSERT INTO app_private.businesses (owner_id, name) VALUES (actor, btrim(p_name))
        ON CONFLICT (owner_id) DO NOTHING;
    SELECT b.id, b.status INTO workspace_id, workspace_state
        FROM app_private.businesses b WHERE b.owner_id = actor FOR UPDATE;
    IF workspace_id IS NULL OR workspace_state IS DISTINCT FROM 'active' THEN
        RAISE EXCEPTION 'WORKSPACE_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;
    RETURN workspace_id;
END;
$onboard$;
GRANT CREATE ON SCHEMA ops_private TO si_onboard;
ALTER FUNCTION ops_private.onboard_workspace(text) OWNER TO si_onboard;
REVOKE CREATE ON SCHEMA ops_private FROM si_onboard;
REVOKE ALL ON FUNCTION ops_private.onboard_workspace(text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION ops_private.onboard_workspace(text) TO si_api;
COMMIT;
