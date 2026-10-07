"""Postgres PoC writer. Requires provisioned tenant and caller-authenticated tenant ID.
No automatic semantic retry. No Qdrant worker implemented here.
"""
import hashlib
import json
from time import perf_counter
from uuid import uuid4
from model import seal

class SemanticConflict(Exception):
    def __init__(self, current_version):
        self.current_version = current_version
        super().__init__(f'Expected version is stale; current={current_version}')

class IdempotencyConflict(Exception): pass


def prepare(tenant, request, memory, key, operation, payload, expected, kek):
    if operation not in ('append', 'update', 'invalidate'):
        raise ValueError('Unknown operation')
    if expected < 0 or (operation == 'invalidate' and payload is not None):
        raise ValueError('Invalid request')
    if operation != 'invalidate' and not isinstance(payload, str):
        raise ValueError('Payload required')
    event = uuid4()
    # All serialization, hashing, RNG and encryption happen before BEGIN.
    body = json.dumps([str(memory), key, operation, payload, expected],
                      ensure_ascii=False, separators=(',', ':')).encode()
    fp = hashlib.sha256(body).digest()
    env = None if operation == 'invalidate' else seal(kek, 'poc-key', payload.encode(), str(tenant), str(event))
    return tenant, request, memory, key, operation, expected, event, fp, env


def ingest(conn, prepared, fail_after_sequence=False):
    tenant, request, memory, key, op, expected, event, fp, env = prepared
    started = perf_counter()
    with conn.transaction():
        conn.execute("SET LOCAL lock_timeout = '10s'")
        conn.execute("SET LOCAL statement_timeout = '15s'")
        conn.execute('SET LOCAL synchronous_commit = on')
        lock_started = perf_counter()
        state = conn.execute('SELECT status FROM tenant_state WHERE tenant_id=%s FOR UPDATE', (tenant,)).fetchone()
        lock_wait_ms = (perf_counter()-lock_started)*1000
        if not state or state[0] != 'active':
            raise ValueError('Tenant unavailable')
        retry = conn.execute('SELECT request_fingerprint,event_id FROM ingest_requests WHERE tenant_id=%s AND request_id=%s', (tenant, request)).fetchone()
        if retry:
            if bytes(retry[0]) != fp:
                raise IdempotencyConflict()
            result = retry[1]
        else:
            old = conn.execute('SELECT current_event_id,memory_version,active,semantic_key FROM memory_current WHERE tenant_id=%s AND memory_id=%s', (tenant, memory)).fetchone()
            version = old[1] if old else 0
            if version != expected:
                raise SemanticConflict(version)
            if (op == 'append' and old) or (op != 'append' and (not old or not old[2])):
                raise SemanticConflict(version)
            if old and old[3] != key:
                raise ValueError('Semantic key cannot change')
            seq = conn.execute('UPDATE tenant_state SET last_sequence=last_sequence+1 WHERE tenant_id=%s RETURNING last_sequence', (tenant,)).fetchone()[0]
            if fail_after_sequence:
                raise RuntimeError('Injected rollback')
            conn.execute('''INSERT INTO memory_events
                (tenant_id,event_id,memory_id,tenant_sequence,memory_version,operation,supersedes_event_id,
                 key_id,wrap_nonce,payload_nonce,encrypted_dek,encrypted_payload)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
                (tenant,event,memory,seq,version+1,op,old[0] if old else None,
                 env['key_id'] if env else None,env['wrap_nonce'] if env else None,
                 env['payload_nonce'] if env else None,env['wrapped_dek'] if env else None,
                 env['payload'] if env else None))
            if old:
                row = conn.execute('''UPDATE memory_current SET current_event_id=%s,memory_version=%s,active=%s
                    WHERE tenant_id=%s AND memory_id=%s AND memory_version=%s RETURNING memory_id''',
                    (event,version+1,op!='invalidate',tenant,memory,expected)).fetchone()
                if not row: raise SemanticConflict(version)
            else:
                conn.execute('INSERT INTO memory_current VALUES (%s,%s,%s,%s,%s,%s)', (tenant,memory,key,event,1,True))
            conn.execute('INSERT INTO ingest_requests VALUES (%s,%s,%s,%s)', (tenant,request,fp,event))
            conn.execute('INSERT INTO projection_outbox (tenant_id,event_id,tenant_sequence) VALUES (%s,%s,%s)', (tenant,event,seq))
            result = event
    # This return happens after successful COMMIT. Metrics collected outside transaction.
    return result, {'transaction_ms':(perf_counter()-started)*1000, 'lock_wait_ms':lock_wait_ms}


def resolve_candidates(conn, tenant, memory_ids):
    # Current replacement is only a candidate: its relevance must be reranked.
    # New memories absent from the index still need pending-overlay search or a completeness barrier.
    return conn.execute('''SELECT e.* FROM memory_current c JOIN memory_events e
        ON (e.tenant_id,e.memory_id,e.memory_version,e.event_id)=
           (c.tenant_id,c.memory_id,c.memory_version,c.current_event_id)
        WHERE c.tenant_id=%s AND c.active AND c.memory_id=ANY(%s::uuid[])''', (tenant,memory_ids)).fetchall()
