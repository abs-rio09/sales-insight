-- SI-05: provider eligibility before setting verified context; locked workspace lookup.
BEGIN;
CREATE FUNCTION ops_private.account_eligible(actor uuid) RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp
AS $$
    SELECT EXISTS (SELECT 1 FROM auth.users u WHERE u.id = actor
        AND u.email_confirmed_at IS NOT NULL AND u.deleted_at IS NULL
        AND u.is_anonymous IS FALSE
        AND (u.banned_until IS NULL OR u.banned_until <= statement_timestamp()));
$$;

CREATE FUNCTION ops_private.current_workspace() RETURNS uuid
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
    IF NOT ops_private.account_eligible(actor) OR
        (account_state IS NOT NULL AND account_state <> 'active') THEN
        RAISE EXCEPTION 'ACCOUNT_UNAVAILABLE' USING ERRCODE = '42501';
    END IF;
    IF account_state IS NULL THEN RETURN NULL; END IF;
    SELECT b.id INTO workspace_id FROM app_private.businesses b
        WHERE b.owner_id = actor AND b.status = 'active' FOR SHARE;
    RETURN workspace_id;
END;
$$;
GRANT CREATE ON SCHEMA ops_private TO si_onboard;
ALTER FUNCTION ops_private.account_eligible(uuid) OWNER TO si_onboard;
ALTER FUNCTION ops_private.current_workspace() OWNER TO si_onboard;
REVOKE CREATE ON SCHEMA ops_private FROM si_onboard;
REVOKE ALL ON FUNCTION ops_private.account_eligible(uuid), ops_private.current_workspace()
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION ops_private.account_eligible(uuid), ops_private.current_workspace() TO si_api;
COMMIT;
