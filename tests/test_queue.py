import os
import tempfile
import unittest
from app import db

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        db.DB=os.path.join(self.temp.name,"test.db")
        db.init()

    def tearDown(self):
        self.temp.cleanup()

    def test_idempotency_and_success(self):
        first,_=db.create_job("alice","request-1","test","success")
        again,created=db.create_job("alice","request-1","test","success")
        self.assertEqual(first,again)
        self.assertFalse(created)
        self.assertEqual(db.account("alice"),{"credits":10,"reserved":1})
        with self.assertRaises(ValueError):
            db.create_job("alice","request-1","different","success")
        job=db.claim(20)
        self.assertTrue(db.finish(job,True))
        self.assertFalse(db.finish(job,True))
        self.assertEqual(db.account("alice"),{"credits":9,"reserved":0})

    def test_failure_and_retry(self):
        jid,_=db.create_job("alice","request-2","test","fail")
        db.finish(db.claim(20),False)
        self.assertEqual(db.get_job("alice",jid)["status"],"queued")
        db.finish(db.claim(20),False)
        self.assertEqual(db.get_job("alice",jid)["status"],"failed")
        self.assertEqual(db.account("alice"),{"credits":10,"reserved":0})

    def test_expired_lease_and_stale_worker(self):
        jid,_=db.create_job("alice","request-3","test","success")
        old=db.claim(-1)
        fresh=db.claim(20)
        self.assertFalse(db.finish(old,True))
        self.assertTrue(db.finish(fresh,True))
        self.assertEqual(db.get_job("alice",jid)["attempts"],2)
        self.assertEqual(db.account("alice"),{"credits":9,"reserved":0})

    def test_owner_isolation_and_over_reservation(self):
        for i in range(10):
            jid,_=db.create_job("alice",str(i),"test","success")
        with self.assertRaises(ValueError):
            db.create_job("alice","11","test","success")
        self.assertIsNone(db.get_job("bob",jid))
        self.assertEqual(db.account("alice")["reserved"],10)

if __name__=="__main__":
    unittest.main()
