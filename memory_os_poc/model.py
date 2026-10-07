"""Executable domain reference; NOT a PostgreSQL or Qdrant adapter."""
from dataclasses import dataclass
from uuid import uuid4
from copy import deepcopy
from threading import RLock
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class Conflict(Exception): pass

@dataclass(frozen=True)
class Event:
    event_id: str
    tenant: str
    memory_id: str
    sequence: int
    version: int
    operation: str
    payload: str | None
    supersedes: str | None

class Memory:
    def __init__(self):
        self.events, self.current, self.requests, self.sequences = [], {}, {}, {}
        self._lock = RLock()

    def ingest(self, tenant, request_id, memory_id, operation, payload=None, expected_version=0):
        if operation not in ('append', 'update', 'invalidate'):
            raise ValueError('Unknown operation')
        if operation != 'invalidate' and not isinstance(payload, str):
            raise ValueError('Payload required')
        if operation == 'invalidate' and payload is not None:
            raise ValueError('Invalidation carries no payload')
        fingerprint = (memory_id, operation, payload, expected_version)
        with self._lock:
            request_key = (tenant, request_id)
            if request_key in self.requests:
                original, event = self.requests[request_key]
                if original != fingerprint:
                    raise Conflict('Idempotency key reused with different input')
                return event
            key = (tenant, memory_id)
            old = self.current.get(key)
            version = old.version if old else 0
            if version != expected_version:
                raise Conflict('Stale expected_version')
            if operation == 'append' and old is not None:
                raise Conflict('Memory already exists')
            if operation != 'append' and (old is None or old.operation == 'invalidate'):
                raise Conflict('No active target')
            seq = self.sequences.get(tenant, 0) + 1
            event = Event(str(uuid4()), tenant, memory_id, seq, version+1,
                          operation, payload, old.event_id if old else None)
            self.events.append(event)
            self.current[key] = event
            self.sequences[tenant] = seq
            self.requests[request_key] = (fingerprint, event)
            return event

    def context(self, tenant, required_memory_ids):
        # Exact-key fallback works even when the vector projection is empty/stale.
        with self._lock:
            return [e for mid in required_memory_ids
                    if (e := self.current.get((tenant, mid))) is not None
                    and e.operation != 'invalidate']

    def validate_candidates(self, tenant, candidates):
        # Candidate = (memory_id, event_id). Stale candidates are discarded.
        with self._lock:
            return [e for mid, eid in candidates
                    if (e := self.current.get((tenant, mid))) is not None
                    and e.event_id == eid and e.operation != 'invalidate']

    def checkpoint(self):
        with self._lock:
            return deepcopy((self.events, self.current, self.requests, self.sequences))

    @classmethod
    def restore(cls, checkpoint):
        instance = cls()
        instance.events, instance.current, instance.requests, instance.sequences = deepcopy(checkpoint)
        return instance

def aad(tenant, event_id):
    # Unambiguous encoding, bound to tenant/event/format. Tenant IDs come from auth.
    return b'memory-os:v1\0' + tenant.encode() + b'\0' + event_id.encode()

def seal(kek, key_id, payload, tenant, event_id):
    dek = AESGCM.generate_key(bit_length=256)
    pn, wn = os.urandom(12), os.urandom(12)
    binding = aad(tenant, event_id)
    return {'format': 1, 'key_id': key_id, 'payload_nonce': pn, 'wrap_nonce': wn,
            'payload': AESGCM(dek).encrypt(pn, payload, binding + b':payload'),
            'wrapped_dek': AESGCM(kek).encrypt(wn, dek, binding + b':dek:' + key_id.encode())}

def open_envelope(kek, envelope, tenant, event_id):
    if envelope['format'] != 1:
        raise ValueError('Unsupported envelope')
    binding = aad(tenant, event_id)
    dek = AESGCM(kek).decrypt(envelope['wrap_nonce'], envelope['wrapped_dek'],
                            binding + b':dek:' + envelope['key_id'].encode())
    return AESGCM(dek).decrypt(envelope['payload_nonce'], envelope['payload'], binding + b':payload')

def rewrap(old_kek, new_kek, envelope, new_key_id, tenant, event_id):
    if envelope['format'] != 1:
        raise ValueError('Unsupported envelope')
    binding = aad(tenant, event_id)
    dek = AESGCM(old_kek).decrypt(envelope['wrap_nonce'], envelope['wrapped_dek'],
                                 binding + b':dek:' + envelope['key_id'].encode())
    result = dict(envelope)
    result['key_id'], result['wrap_nonce'] = new_key_id, os.urandom(12)
    result['wrapped_dek'] = AESGCM(new_kek).encrypt(result['wrap_nonce'], dek,
                                                 binding + b':dek:' + new_key_id.encode())
    return result
