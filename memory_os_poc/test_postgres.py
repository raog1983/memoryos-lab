"""Run only against a disposable DATABASE_URL; uses and removes an isolated schema."""
import os
import unittest
from pathlib import Path
from uuid import uuid4
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
import psycopg
from psycopg import sql
from postgres_adapter import prepare, ingest, SemanticConflict, resolve_candidates

class PostgresConcurrency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ['DATABASE_URL']
        cls.schema = 'poc_' + uuid4().hex
        with psycopg.connect(cls.dsn, autocommit=True) as c:
            c.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(cls.schema)))
            c.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(cls.schema)))
            c.execute(Path(__file__).with_name('schema.sql').read_text())

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(cls.dsn, autocommit=True) as c:
            c.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(cls.schema)))

    def connect(self):
        c = psycopg.connect(self.dsn, autocommit=True)
        c.execute(sql.SQL('SET search_path TO {}').format(sql.Identifier(self.schema)))
        return c

    def setUp(self):
        self.tenant,self.memory,self.kek = uuid4(),uuid4(),os.urandom(32)
        with self.connect() as c:
            c.execute('INSERT INTO tenant_state (tenant_id) VALUES (%s)', (self.tenant,))
            self.original = ingest(c,self.prepared('append',0))[0]

    def prepared(self,op,version,request=None):
        return prepare(self.tenant,request or uuid4(),self.memory,'diet',op,
                       None if op=='invalidate' else 'salada',version,self.kek)

    def race(self, requests):
        barrier = Barrier(50)
        def run(p):
            with self.connect() as c:
                barrier.wait(timeout=30)
                try: return ('ok',ingest(c,p))
                except SemanticConflict as e: return ('conflict',e.current_version)
        with ThreadPoolExecutor(max_workers=50) as pool:
            return list(pool.map(run,requests))

    def test_fifty_updates_one_winner(self):
        result = self.race([self.prepared('update',1) for _ in range(50)])
        self.assertEqual(sum(r[0]=='ok' for r in result),1)
        self.assertEqual(sum(r[0]=='conflict' for r in result),49)
        with self.connect() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM memory_events WHERE tenant_id=%s',(self.tenant,)).fetchone()[0],2)

    def test_fifty_identical_retries(self):
        p = self.prepared('update',1)
        result = self.race([p]*50)
        self.assertEqual({r[0] for r in result},{'ok'})
        self.assertEqual(len({r[1][0] for r in result}),1)

    def test_rollback_counter_and_current_replacement(self):
        with self.connect() as c:
            with self.assertRaises(RuntimeError): ingest(c,self.prepared('update',1),True)
            self.assertEqual(c.execute('SELECT last_sequence FROM tenant_state WHERE tenant_id=%s',(self.tenant,)).fetchone()[0],1)
            new = ingest(c,self.prepared('update',1))[0]
            candidates = resolve_candidates(c,self.tenant,[self.memory])
            self.assertEqual(candidates[0][1],new)
            self.assertNotEqual(new,self.original)
            ingest(c,self.prepared('invalidate',2))
            self.assertEqual(resolve_candidates(c,self.tenant,[self.memory]),[])

if __name__ == '__main__': unittest.main()
