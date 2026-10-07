-- Proposed PostgreSQL schema. Not executed in this environment.
CREATE TABLE tenant_state (
    tenant_id uuid PRIMARY KEY,
    last_sequence bigint NOT NULL DEFAULT 0 CHECK (last_sequence >= 0),
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active','blocked','revoked'))
);
CREATE TABLE memory_events (
    tenant_id uuid NOT NULL REFERENCES tenant_state,
    event_id uuid NOT NULL,
    memory_id uuid NOT NULL,
    tenant_sequence bigint NOT NULL CHECK (tenant_sequence > 0),
    memory_version bigint NOT NULL CHECK (memory_version > 0),
    operation text NOT NULL CHECK (operation IN ('append','update','invalidate')),
    supersedes_event_id uuid,
    format_version smallint NOT NULL DEFAULT 1,
    key_id text,
    wrap_nonce bytea,
    payload_nonce bytea,
    encrypted_dek bytea,
    encrypted_payload bytea,
    transaction_started_at timestamptz NOT NULL DEFAULT transaction_timestamp(),
    PRIMARY KEY (tenant_id,event_id),
    UNIQUE (tenant_id,tenant_sequence),
    UNIQUE (tenant_id,memory_id,memory_version),
    UNIQUE (tenant_id,memory_id,memory_version,event_id),
    UNIQUE (tenant_id,event_id,tenant_sequence),
    FOREIGN KEY (tenant_id,supersedes_event_id) REFERENCES memory_events(tenant_id,event_id),
    CHECK (operation = 'invalidate' OR
           (key_id IS NOT NULL AND wrap_nonce IS NOT NULL AND payload_nonce IS NOT NULL AND octet_length(wrap_nonce)=12 AND
            octet_length(payload_nonce)=12 AND encrypted_dek IS NOT NULL AND encrypted_payload IS NOT NULL))
);
CREATE TABLE memory_current (
    tenant_id uuid NOT NULL,
    memory_id uuid NOT NULL,
    semantic_key text NOT NULL,
    current_event_id uuid NOT NULL,
    memory_version bigint NOT NULL,
    active boolean NOT NULL,
    PRIMARY KEY (tenant_id,memory_id),
    UNIQUE (tenant_id,semantic_key),
    FOREIGN KEY (tenant_id,memory_id,memory_version,current_event_id)
      REFERENCES memory_events(tenant_id,memory_id,memory_version,event_id),
    CHECK (memory_version > 0)
);
CREATE TABLE ingest_requests (
    tenant_id uuid NOT NULL,
    request_id uuid NOT NULL,
    request_fingerprint bytea NOT NULL,
    event_id uuid NOT NULL,
    PRIMARY KEY (tenant_id,request_id),
    FOREIGN KEY (tenant_id,event_id) REFERENCES memory_events(tenant_id,event_id)
);
CREATE TABLE projection_outbox (
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL,
    tenant_sequence bigint NOT NULL,
    state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending','inflight','applied')),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    retry_at timestamptz,
    lease_until timestamptz,
    lease_token uuid,
    PRIMARY KEY (tenant_id,event_id),
    FOREIGN KEY (tenant_id,event_id) REFERENCES memory_events(tenant_id,event_id)
);
ALTER TABLE projection_outbox ADD CONSTRAINT outbox_event_sequence
FOREIGN KEY (tenant_id,event_id,tenant_sequence)
REFERENCES memory_events(tenant_id,event_id,tenant_sequence);
CREATE INDEX pending_by_tenant ON projection_outbox(tenant_id,tenant_sequence)
WHERE state <> 'applied';

-- Writer protocol (application implementation still required):
-- BEGIN;
-- SELECT * FROM tenant_state WHERE tenant_id=$1 FOR UPDATE;
-- Reject non-active tenant. Check ingest_requests BEFORE expected_version.
-- On matching retry return original event; on different fingerprint reject.
-- Lock/read memory_current; validate ownership, active target, expected_version.
-- UPDATE tenant_state SET last_sequence=last_sequence+1 WHERE tenant_id=$1
-- RETURNING last_sequence;
-- INSERT event, update current, INSERT request and INSERT outbox in SAME transaction.
-- COMMIT before responding. Keep synchronous_commit=on for local WAL durability.
-- Tenant row lock is held through commit, serializing commits for that tenant.
-- Every writer must follow this protocol; enforce through role/API permissions.
-- Worker must claim ONLY the earliest unapplied event of each tenant.
-- A leased/failed earlier event blocks later ones for that tenant, not other tenants.
-- Lease expiration permits retry; fencing token guards local ACK updates.
-- External vector updates also require stale-version protection/reconciliation.
