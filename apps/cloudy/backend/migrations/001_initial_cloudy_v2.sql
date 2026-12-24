-- Cloudy v2 initial schema. PostgreSQL 16+ syntax; tested on isolated PG only.
-- Operator must provision distinct NOLOGIN, NOBYPASSRLS group roles
-- cloudy_app_runtime and cloudy_adk_runtime before this transaction.
-- Run as a dedicated migration owner, never as application login.
BEGIN;

CREATE SCHEMA cloudy_app;
CREATE SCHEMA adk_runtime;
REVOKE ALL ON SCHEMA cloudy_app, adk_runtime FROM PUBLIC;
GRANT USAGE ON SCHEMA cloudy_app TO cloudy_app_runtime;
GRANT USAGE, CREATE ON SCHEMA adk_runtime TO cloudy_adk_runtime;

-- Invalid or absent scope fails closed. The trusted backend sets this using
-- set_config(..., true) inside a short authenticated transaction.
CREATE FUNCTION cloudy_app.current_tenant() RETURNS uuid
LANGUAGE plpgsql STABLE SET search_path = pg_catalog AS $$
BEGIN
    RETURN nullif(current_setting('cloudy.tenant_id', true), '')::uuid;
EXCEPTION WHEN invalid_text_representation THEN
    RETURN NULL;
END;
$$;
REVOKE ALL ON FUNCTION cloudy_app.current_tenant() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION cloudy_app.current_tenant() TO cloudy_app_runtime;

CREATE TABLE cloudy_app.tenant (
    tenant_id uuid PRIMARY KEY,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE cloudy_app.member (
    tenant_id uuid NOT NULL REFERENCES cloudy_app.tenant(tenant_id),
    user_id uuid NOT NULL,
    role text NOT NULL CHECK (role IN ('owner','member')),
    consent_version text,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,user_id)
);
CREATE TABLE cloudy_app.conversation (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    owner_user_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('main','subchat')),
    parent_id uuid,
    title text NOT NULL DEFAULT '',
    revision bigint NOT NULL DEFAULT 1 CHECK (revision > 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,owner_user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,parent_id) REFERENCES cloudy_app.conversation(tenant_id,id),
    CHECK (kind <> 'main' OR parent_id IS NULL),
    CHECK (parent_id IS NULL OR parent_id <> id)
);
CREATE UNIQUE INDEX one_main_per_user ON cloudy_app.conversation(tenant_id,owner_user_id)
WHERE kind = 'main';
CREATE TABLE cloudy_app.area (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    owner_user_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,owner_user_id) REFERENCES cloudy_app.member(tenant_id,user_id)
);
CREATE TABLE cloudy_app.area_version (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    area_id uuid NOT NULL,
    revision bigint NOT NULL CHECK (revision > 0),
    geometry jsonb NOT NULL CHECK (jsonb_typeof(geometry) = 'object'),
    geometry_sha256 text NOT NULL CHECK (geometry_sha256 ~ '^[0-9a-f]{64}$'),
    area_m2 numeric NOT NULL CHECK (area_m2 > 0 AND area_m2 < 'Infinity'::numeric),
    boundary_source text NOT NULL,
    consent_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,area_id,revision),
    FOREIGN KEY (tenant_id,area_id) REFERENCES cloudy_app.area(tenant_id,id)
);
CREATE TABLE cloudy_app.run (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    area_version_id uuid,
    kind text NOT NULL CHECK (kind IN ('chat','research','watch')),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','waiting','succeeded','partial','failed','cancelled')),
    request_key text NOT NULL CHECK (length(request_key) BETWEEN 1 AND 128),
    request_sha256 text NOT NULL CHECK (request_sha256 ~ '^[0-9a-f]{64}$'),
    budget jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(budget) = 'object'),
    model_revision text,
    lease_epoch bigint NOT NULL DEFAULT 0 CHECK (lease_epoch >= 0),
    cancel_requested boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    deadline_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,user_id,request_key),
    UNIQUE (tenant_id,id,area_version_id),
    FOREIGN KEY (tenant_id,user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,conversation_id) REFERENCES cloudy_app.conversation(tenant_id,id),
    FOREIGN KEY (tenant_id,area_version_id) REFERENCES cloudy_app.area_version(tenant_id,id),
    CHECK (deadline_at > created_at)
);
CREATE INDEX run_ready ON cloudy_app.run(tenant_id,status,created_at) WHERE status = 'queued';
CREATE TABLE cloudy_app.message (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    author_user_id uuid NOT NULL,
    run_id uuid,
    reply_to uuid,
    role text NOT NULL CHECK (role IN ('user','assistant')),
    content text NOT NULL,
    seq bigint NOT NULL CHECK (seq > 0),
    client_request_id text,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,conversation_id,seq),
    UNIQUE (tenant_id,conversation_id,author_user_id,client_request_id),
    UNIQUE (tenant_id,conversation_id,id),
    FOREIGN KEY (tenant_id,author_user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,conversation_id) REFERENCES cloudy_app.conversation(tenant_id,id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id),
    FOREIGN KEY (tenant_id,conversation_id,reply_to) REFERENCES cloudy_app.message(tenant_id,conversation_id,id)
);
CREATE TABLE cloudy_app.attempt (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    epoch bigint NOT NULL CHECK (epoch > 0),
    lane text NOT NULL,
    lease_expires_at timestamptz NOT NULL,
    heartbeat_at timestamptz NOT NULL DEFAULT now(),
    ended_at timestamptz,
    retry_reason text,
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,run_id,epoch),
    UNIQUE (tenant_id,run_id,id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id)
);
CREATE UNIQUE INDEX one_active_attempt ON cloudy_app.attempt(tenant_id,run_id) WHERE ended_at IS NULL;
CREATE TABLE cloudy_app.checkpoint (
    tenant_id uuid NOT NULL,
    run_id uuid NOT NULL,
    seq bigint NOT NULL CHECK (seq > 0),
    schema_version text NOT NULL,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,run_id,seq),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id)
);
CREATE TABLE cloudy_app.operation_call (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    attempt_id uuid NOT NULL,
    operation text NOT NULL,
    parameter_sha256 text NOT NULL CHECK (parameter_sha256 ~ '^[0-9a-f]{64}$'),
    idempotency_key text NOT NULL,
    source_revision text,
    reserved_units numeric NOT NULL CHECK (reserved_units >= 0 AND reserved_units < 'Infinity'::numeric),
    actual_units numeric CHECK (actual_units >= 0 AND actual_units < 'Infinity'::numeric),
    status text NOT NULL CHECK (status IN ('reserved','dispatched','succeeded','failed','uncertain','reconciled')),
    provider_request_id text,
    error_code text,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,run_id,idempotency_key),
    FOREIGN KEY (tenant_id,run_id,attempt_id) REFERENCES cloudy_app.attempt(tenant_id,run_id,id)
);
CREATE TABLE cloudy_app.artifact (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    storage_key text NOT NULL,
    media_type text NOT NULL,
    byte_length bigint NOT NULL CHECK (byte_length >= 0),
    sha256 text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,storage_key),
    UNIQUE (tenant_id,run_id,id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id)
);
CREATE TABLE cloudy_app.farm_event (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    area_version_id uuid NOT NULL,
    owner_user_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('crop','sowing_window','growth_stage','irrigation','harvest','fertilizer','pest','photo')),
    observed_from timestamptz NOT NULL,
    observed_to timestamptz,
    reported_at timestamptz NOT NULL DEFAULT now(),
    source text NOT NULL CHECK (source IN ('user_reported','sensor','verified_external')),
    season text,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    revision_of uuid,
    artifact_id uuid,
    consent_version text NOT NULL,
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,area_version_id) REFERENCES cloudy_app.area_version(tenant_id,id),
    FOREIGN KEY (tenant_id,owner_user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,revision_of) REFERENCES cloudy_app.farm_event(tenant_id,id),
    FOREIGN KEY (tenant_id,artifact_id) REFERENCES cloudy_app.artifact(tenant_id,id),
    CHECK (observed_to IS NULL OR observed_to >= observed_from)
);
CREATE TABLE cloudy_app.memory (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    area_version_id uuid,
    conversation_id uuid,
    farm_event_id uuid,
    scope text NOT NULL CHECK (scope IN ('conversation','area','season','preference')),
    fact_type text NOT NULL,
    payload jsonb NOT NULL,
    season text,
    expires_at timestamptz,
    deleted_at timestamptz,
    revision bigint NOT NULL DEFAULT 1 CHECK (revision > 0),
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,area_version_id) REFERENCES cloudy_app.area_version(tenant_id,id),
    FOREIGN KEY (tenant_id,conversation_id) REFERENCES cloudy_app.conversation(tenant_id,id),
    FOREIGN KEY (tenant_id,farm_event_id) REFERENCES cloudy_app.farm_event(tenant_id,id)
);
CREATE TABLE cloudy_app.evidence_receipt (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    area_version_id uuid NOT NULL,
    schema_version text NOT NULL,
    receipt jsonb NOT NULL CHECK (jsonb_typeof(receipt) = 'object'),
    artifact_id uuid,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,run_id,id),
    FOREIGN KEY (tenant_id,run_id,area_version_id) REFERENCES cloudy_app.run(tenant_id,id,area_version_id),
    FOREIGN KEY (tenant_id,area_version_id) REFERENCES cloudy_app.area_version(tenant_id,id),
    FOREIGN KEY (tenant_id,run_id,artifact_id) REFERENCES cloudy_app.artifact(tenant_id,run_id,id),
    CHECK (receipt ->> 'tenant_id' IS NOT DISTINCT FROM tenant_id::text),
    CHECK (receipt ->> 'run_id' IS NOT DISTINCT FROM run_id::text),
    CHECK (receipt ->> 'area_version_id' IS NOT DISTINCT FROM area_version_id::text),
    CHECK (receipt ->> 'evidence_id' IS NOT DISTINCT FROM id::text)
);
CREATE TABLE cloudy_app.claim (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    schema_version text NOT NULL,
    claim jsonb NOT NULL CHECK (jsonb_typeof(claim) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,run_id,evidence_id) REFERENCES cloudy_app.evidence_receipt(tenant_id,run_id,id),
    CHECK (claim ->> 'evidence_id' IS NOT DISTINCT FROM evidence_id::text)
);
CREATE TABLE cloudy_app.run_event (
    tenant_id uuid NOT NULL,
    run_id uuid NOT NULL,
    seq bigint NOT NULL CHECK (seq > 0),
    event_id uuid NOT NULL DEFAULT gen_random_uuid(),
    event_type text NOT NULL,
    schema_version text NOT NULL DEFAULT 'cloudy-event.v1',
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    committed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,run_id,seq),
    UNIQUE (tenant_id,event_id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id)
);
CREATE UNIQUE INDEX one_terminal_event ON cloudy_app.run_event(tenant_id,run_id)
WHERE event_type IN ('run.succeeded','run.partial','run.failed','run.cancelled');
CREATE TABLE cloudy_app.watch (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    area_version_id uuid NOT NULL,
    criteria jsonb NOT NULL CHECK (jsonb_typeof(criteria) = 'object'),
    cadence_seconds integer NOT NULL CHECK (cadence_seconds > 0),
    timezone text NOT NULL,
    next_due timestamptz NOT NULL,
    enabled boolean NOT NULL DEFAULT true,
    consent_version text NOT NULL,
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,area_version_id) REFERENCES cloudy_app.area_version(tenant_id,id)
);
CREATE TABLE cloudy_app.outbox (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    watch_id uuid NOT NULL,
    dedup_key text NOT NULL,
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    state text NOT NULL CHECK (state IN ('queued','sending','sent','uncertain','failed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    UNIQUE (tenant_id,watch_id,dedup_key),
    FOREIGN KEY (tenant_id,watch_id) REFERENCES cloudy_app.watch(tenant_id,id)
);
CREATE TABLE cloudy_app.pending_input (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    run_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('pending','answered','expired','cancelled')),
    request jsonb NOT NULL CHECK (jsonb_typeof(request) = 'object'),
    response jsonb,
    requested_at timestamptz NOT NULL DEFAULT now(),
    deadline_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id)
);
CREATE TABLE cloudy_app.audit (
    tenant_id uuid NOT NULL,
    id uuid NOT NULL,
    actor_user_id uuid,
    run_id uuid,
    action_code text NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id,id),
    FOREIGN KEY (tenant_id,actor_user_id) REFERENCES cloudy_app.member(tenant_id,user_id),
    FOREIGN KEY (tenant_id,run_id) REFERENCES cloudy_app.run(tenant_id,id)
);

-- Public metadata registry is read-only to the application role. No credentials
-- or tenant-derived evidence may enter this table.
CREATE TABLE cloudy_app.source_descriptor (
    source_id text NOT NULL,
    revision text NOT NULL,
    descriptor jsonb NOT NULL CHECK (jsonb_typeof(descriptor) = 'object'),
    PRIMARY KEY (source_id,revision)
);
GRANT SELECT ON cloudy_app.source_descriptor TO cloudy_app_runtime;

-- Every private table, including tenant/member itself, receives FORCE RLS.
-- A migration may add private tables only with matching audit coverage.
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'tenant','member','conversation','area','area_version','run','message','attempt',
        'checkpoint','operation_call','artifact','farm_event','memory','evidence_receipt',
        'claim','run_event','watch','outbox','pending_input','audit'
    ] LOOP
        EXECUTE format('ALTER TABLE cloudy_app.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('ALTER TABLE cloudy_app.%I FORCE ROW LEVEL SECURITY',t);
        EXECUTE format(
          'CREATE POLICY tenant_scope ON cloudy_app.%I TO cloudy_app_runtime USING (tenant_id=cloudy_app.current_tenant()) WITH CHECK (tenant_id=cloudy_app.current_tenant())',t
        );
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON cloudy_app.%I TO cloudy_app_runtime',t);
    END LOOP;
END;
$$;
-- Administrative membership and tenant creation are not application CRUD.
REVOKE INSERT, UPDATE, DELETE ON cloudy_app.tenant, cloudy_app.member FROM cloudy_app_runtime;
-- Append-only authoritative records. Retention/deletion uses separate, reviewed maintenance.
REVOKE UPDATE, DELETE ON cloudy_app.area_version, cloudy_app.message,
    cloudy_app.checkpoint, cloudy_app.farm_event, cloudy_app.evidence_receipt,
    cloudy_app.claim, cloudy_app.run_event, cloudy_app.audit FROM cloudy_app_runtime;

COMMIT;
