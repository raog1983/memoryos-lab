import unittest
from concurrent.futures import ThreadPoolExecutor
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from model import Memory, Conflict, seal, open_envelope, rewrap

class DomainTests(unittest.TestCase):
    def setUp(self):
        self.m = Memory()
        self.first = self.m.ingest('A', 'r1', 'availability.wednesday', 'append', 'Unavailable')

    def test_update_with_stale_vector_and_exact_fallback(self):
        new = self.m.ingest('A','r2','availability.wednesday','update','Available',1)
        self.assertEqual(self.m.validate_candidates('A', [('availability.wednesday',self.first.event_id)]), [])
        self.assertEqual(self.m.context('A',['availability.wednesday']), [new])
        self.assertEqual(len(self.m.events), 2)
        self.assertEqual(new.supersedes, self.first.event_id)

    def test_retry_does_not_duplicate(self):
        self.assertEqual(self.m.ingest('A','r1','availability.wednesday','append','Unavailable'), self.first)
        self.assertEqual(len(self.m.events), 1)

    def test_reused_request_rejected(self):
        with self.assertRaises(Conflict):
            self.m.ingest('A','r1','availability.wednesday','append','Changed')

    def test_invalidation_blocks_stale_candidate(self):
        self.m.ingest('A','r2','availability.wednesday','invalidate',expected_version=1)
        self.assertEqual(self.m.context('A',['availability.wednesday']), [])
        self.assertEqual(self.m.validate_candidates('A',[('availability.wednesday',self.first.event_id)]), [])

    def test_tenant_isolation(self):
        self.assertEqual(self.m.context('B',['availability.wednesday']), [])
        with self.assertRaises(Conflict):
            self.m.ingest('B','r2','availability.wednesday','update','Available',1)

    def test_stale_update_rejected(self):
        self.m.ingest('A','r2','availability.wednesday','update','Available',1)
        with self.assertRaises(Conflict):
            self.m.ingest('A','r3','availability.wednesday','update','Unavailable',1)

    def test_checkpoint_preserves_history_and_idempotency(self):
        restored = Memory.restore(self.m.checkpoint())
        self.assertEqual(restored.ingest('A','r1','availability.wednesday','append','Unavailable'), self.first)
        self.assertEqual(restored.context('A',['availability.wednesday']), [self.first])

    def test_concurrent_updates_have_one_winner(self):
        def update(i):
            try:
                return self.m.ingest('A',str(i),'availability.wednesday','update',str(i),1)
            except Conflict:
                return None
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(update, range(20)))
        self.assertEqual(sum(x is not None for x in results), 1)
        self.assertEqual([x.sequence for x in self.m.events], [1,2])

class CryptoTests(unittest.TestCase):
    def setUp(self):
        self.k = AESGCM.generate_key(bit_length=256)
        self.e = seal(self.k,'k1',b'Available','A','event1')

    def test_roundtrip(self):
        self.assertEqual(open_envelope(self.k,self.e,'A','event1'), b'Available')

    def test_nonces_are_random_and_correct_size(self):
        other = seal(self.k,'k1',b'Available','A','event1')
        for field in ('wrap_nonce','payload_nonce'):
            self.assertEqual(len(self.e[field]),12)
            self.assertNotEqual(self.e[field],other[field])

    def test_wrong_tenant_or_event_rejected(self):
        for tenant,event in [('B','event1'),('A','event2')]:
            with self.assertRaises(InvalidTag): open_envelope(self.k,self.e,tenant,event)

    def test_tampering_rejected(self):
        bad = dict(self.e)
        bad['payload'] = bytes([self.e['payload'][0] ^ 1]) + self.e['payload'][1:]
        with self.assertRaises(InvalidTag): open_envelope(self.k,bad,'A','event1')

    def test_rewrap_leaves_payload_unchanged(self):
        new_kek = AESGCM.generate_key(bit_length=256)
        rotated = rewrap(self.k,new_kek,self.e,'k2','A','event1')
        self.assertEqual(rotated['payload'],self.e['payload'])
        self.assertEqual(rotated['payload_nonce'],self.e['payload_nonce'])
        self.assertEqual(open_envelope(new_kek,rotated,'A','event1'),b'Available')
        with self.assertRaises(InvalidTag): open_envelope(self.k,rotated,'A','event1')

    def test_unknown_format_rejected(self):
        bad = dict(self.e, format=2)
        with self.assertRaises(ValueError): open_envelope(self.k,bad,'A','event1')

if __name__ == '__main__': unittest.main(verbosity=2)
