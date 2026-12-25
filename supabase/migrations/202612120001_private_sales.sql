-- SI-04: apply once to a local PostgreSQL/Supabase database as migration admin.
-- auth.users, anon and authenticated are provider-owned prerequisites.
-- Runtime gets scoped reads only. Mutations await reviewed SI-05/06 functions.
BEGIN;
CREATE ROLE si_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
-- Supabase's migration role is not a superuser, so it must join the owner roles it creates.
GRANT si_owner TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;
CREATE ROLE si_api LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
CREATE SCHEMA app_private AUTHORIZATION si_owner;
CREATE SCHEMA stage_private AUTHORIZATION si_owner;
CREATE SCHEMA ops_private AUTHORIZATION si_owner;
REVOKE ALL ON SCHEMA app_private, stage_private, ops_private FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE si_owner REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE si_owner REVOKE ALL ON SEQUENCES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE si_owner REVOKE ALL ON FUNCTIONS FROM PUBLIC, anon, authenticated;
SET LOCAL ROLE si_owner;
CREATE DOMAIN app_private.source_id AS text CHECK (
    length(VALUE) BETWEEN 1 AND 100 AND VALUE = btrim(VALUE)
    AND VALUE !~ '[[:cntrl:]]'
);
-- Unconstrained NUMERIC + explicit scale avoids silent NUMERIC(p,2) rounding.
CREATE DOMAIN app_private.price_bdt AS numeric CHECK (
    VALUE >= 0 AND VALUE <= 1000000000 AND scale(VALUE) <= 2
);
CREATE DOMAIN app_private.discount_bdt AS numeric CHECK (
    VALUE >= 0 AND VALUE <= 10000000000000 AND scale(VALUE) <= 2
);
CREATE TABLE app_private.account_lifecycle (
    user_id uuid PRIMARY KEY, -- deliberately survives deletion of auth.users
    state text NOT NULL DEFAULT 'active' CHECK (state IN ('active','deleting','deleted')),
    version bigint NOT NULL DEFAULT 1 CHECK (version > 0)
);
CREATE TABLE app_private.businesses (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    owner_id uuid NOT NULL UNIQUE,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 200),
    timezone text NOT NULL DEFAULT 'Asia/Dhaka' CHECK (timezone = 'Asia/Dhaka'),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','deleting')),
    lifecycle_version bigint NOT NULL DEFAULT 1 CHECK (lifecycle_version > 0),
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app_private.imports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    business_id uuid NOT NULL REFERENCES app_private.businesses(id),
    kind text NOT NULL CHECK (kind IN ('sales','reviews')),
    content_hash text NOT NULL CHECK (content_hash ~ '^[0-9a-f]{64}$'),
    status text NOT NULL DEFAULT 'validated' CHECK (status IN ('validated','committed','failed','deleted')),
    row_count integer NOT NULL CHECK (row_count BETWEEN 0 AND 10000),
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL DEFAULT (now() + interval '24 hours'),
    UNIQUE (business_id, id),
    CHECK (expires_at > created_at AND expires_at <= created_at + interval '24 hours')
);
CREATE UNIQUE INDEX imports_committed_hash ON app_private.imports (business_id, kind, content_hash)
    WHERE status = 'committed';
CREATE TABLE app_private.orders (
    business_id uuid NOT NULL REFERENCES app_private.businesses(id),
    order_id app_private.source_id NOT NULL,
    order_date date NOT NULL CHECK (order_date BETWEEN DATE '0001-01-01' AND DATE '9999-12-31'),
    order_time time,
    PRIMARY KEY (business_id, order_id)
);
CREATE TABLE app_private.sales (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    business_id uuid NOT NULL,
    import_id uuid NOT NULL,
    order_id app_private.source_id NOT NULL,
    line_id app_private.source_id NOT NULL,
    reported_order_date date NOT NULL,
    reported_order_time time,
    product_name text NOT NULL CHECK (length(btrim(product_name)) BETWEEN 1 AND 200),
    product_key text NOT NULL CHECK (length(product_key) BETWEEN 5 AND 1000 AND product_key ~ '^(sku|name):.+$'),
    sku text CHECK (length(sku) BETWEEN 1 AND 100),
    quantity integer NOT NULL CHECK (quantity BETWEEN 1 AND 10000),
    unit_price app_private.price_bdt NOT NULL,
    discount_amount app_private.discount_bdt NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    CHECK (discount_amount <= quantity::numeric * unit_price),
    UNIQUE (business_id, line_id),
    FOREIGN KEY (business_id, import_id) REFERENCES app_private.imports(business_id, id),
    FOREIGN KEY (business_id, order_id) REFERENCES app_private.orders(business_id, order_id)
);
-- Stages may refer to orders not yet committed. LIKE does not copy foreign keys.
CREATE TABLE stage_private.staged_sales (
    LIKE app_private.sales INCLUDING DEFAULTS INCLUDING CONSTRAINTS,
    row_number integer NOT NULL CHECK (row_number BETWEEN 1 AND 10000),
    expires_at timestamptz NOT NULL DEFAULT (now() + interval '24 hours'),
    PRIMARY KEY (business_id, import_id, row_number),
    FOREIGN KEY (business_id, import_id) REFERENCES app_private.imports(business_id, id),
    CHECK (expires_at > created_at AND expires_at <= created_at + interval '24 hours')
);
CREATE INDEX sales_import ON app_private.sales (business_id, import_id);
CREATE INDEX sales_order ON app_private.sales (business_id, order_id);
CREATE INDEX orders_date ON app_private.orders (business_id, order_date);
CREATE INDEX stages_expiry ON stage_private.staged_sales (expires_at);
GRANT USAGE ON SCHEMA app_private, stage_private TO si_api;
GRANT SELECT ON ALL TABLES IN SCHEMA app_private, stage_private TO si_api;
DO $policies$
DECLARE target text;
BEGIN
    FOREACH target IN ARRAY ARRAY['app_private.account_lifecycle','app_private.businesses',
        'app_private.imports','app_private.orders','app_private.sales','stage_private.staged_sales']
    LOOP
        EXECUTE 'ALTER TABLE ' || target || ' ENABLE ROW LEVEL SECURITY';
        EXECUTE 'ALTER TABLE ' || target || ' FORCE ROW LEVEL SECURITY';
    END LOOP;
END
$policies$;
CREATE POLICY eligible_account ON app_private.account_lifecycle FOR SELECT TO si_api USING (
    user_id::text = nullif(current_setting('app.user_id', true), '') AND state = 'active'
);
CREATE POLICY owned_workspace ON app_private.businesses FOR SELECT TO si_api USING (
    owner_id::text = nullif(current_setting('app.user_id', true), '') AND status = 'active'
    AND EXISTS (SELECT 1 FROM app_private.account_lifecycle a WHERE a.user_id = owner_id)
);
DO $policies$
DECLARE target text;
BEGIN
    FOREACH target IN ARRAY ARRAY['app_private.imports','app_private.orders','app_private.sales','stage_private.staged_sales']
    LOOP
        EXECUTE 'CREATE POLICY active_workspace ON ' || target ||
            ' FOR SELECT TO si_api USING (EXISTS (SELECT 1 FROM app_private.businesses b WHERE b.id = business_id))';
    END LOOP;
END
$policies$;
CREATE POLICY unexpired_stage ON stage_private.staged_sales AS RESTRICTIVE FOR SELECT TO si_api
    USING (expires_at > current_timestamp);
RESET ROLE;
-- Added by the migration role, because it cannot pass its auth schema access on to si_owner.
ALTER TABLE app_private.businesses ADD FOREIGN KEY (owner_id) REFERENCES auth.users(id);
COMMIT;
