"""Интеграционные тесты HTTP API, транзакций и Worker на временной SQLite."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from shop import db, init_db, worker
from shop.command import app as command
from shop.query import app as query
from shop.benchmark import measure


class CQRSIntegration(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        path=Path(self.temp.name)/"test.sqlite"
        self.patches=[patch.object(db,"SQLITE_PATH",path),patch.object(init_db,"SQLITE_PATH",path),
                      patch.object(db,"POSTGRES",False),patch.object(init_db,"POSTGRES",False),
                      patch.object(worker,"POSTGRES",False)]
        for p in self.patches:p.start()
        self.addCleanup(self.temp.cleanup)
        for p in self.patches:self.addCleanup(p.stop)
        init_db.initialize(200)
        self.command=command.test_client()
        self.query=query.test_client()

    def stock(self):
        w=self.command.get("/api/demo/write").json
        r=self.query.get("/api/demo/read").json
        return w["products"][0]["stock"],r["products"][0]["stock"]

    def drain(self):
        count=0
        while worker.process_one():count+=1
        return count

    def test_initial_catalog_and_filters(self):
        products=self.query.get("/api/query/catalog").json["items"]
        self.assertEqual(len(products),10)
        self.assertEqual(len(self.query.get("/api/query/catalog?category=CPU").json["items"]),2)
        self.assertEqual(self.query.get("/api/query/catalog?q=RTX").json["items"][0]["id"],1)
        self.assertEqual(self.stock(),(1,1))

    def test_pause_resume_price_projection(self):
        self.command.post("/api/demo/worker",json={"paused":True})
        response=self.command.post("/api/commands/products/1/price",json={"value":60000})
        self.assertEqual(response.status_code,200)
        self.assertFalse(worker.process_one())
        w=self.command.get("/api/demo/write").json
        r=self.query.get("/api/demo/read").json
        self.assertEqual((w["products"][0]["price"],r["products"][0]["price"]),(60000,61990))
        self.assertEqual(w["pending"],1)
        self.command.post("/api/demo/worker",json={"paused":False})
        self.assertEqual(self.drain(),1)
        self.assertEqual(self.query.get("/api/demo/read").json["products"][0]["price"],60000)
        self.assertEqual(self.command.get("/api/demo/write").json["pending"],0)
        self.assertFalse(worker.process_one())

    def test_concurrent_purchase_only_one_succeeds(self):
        self.command.post("/api/demo/worker",json={"paused":True})
        def buy(_):
            with command.test_client() as client:
                return client.post("/api/commands/orders",json={"items":[{"id":1,"quantity":1}]}).status_code
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes=list(pool.map(buy,range(2)))
        self.assertEqual(sorted(codes),[201,409])
        self.assertEqual(self.stock(),(0,1))
        self.assertEqual(self.command.get("/api/demo/write").json["orders"],1)
        self.assertEqual(self.query.get("/api/query/orders").json["items"],[])
        self.command.post("/api/demo/worker",json={"paused":False})
        self.assertEqual(self.drain(),1)
        self.assertEqual(self.stock(),(0,0))
        self.assertEqual(len(self.query.get("/api/query/orders").json["items"]),1)

    def test_failed_cart_rolls_back_all_changes(self):
        response=self.command.post("/api/commands/orders",json={"items":[{"id":1,"quantity":1},{"id":2,"quantity":99}]})
        self.assertEqual(response.status_code,409)
        self.assertEqual(self.stock(),(1,1))
        status=self.command.get("/api/demo/write").json
        self.assertEqual(status["orders"],0)
        self.assertEqual(status["total"],0)

    def test_duplicate_items_and_invalid_quantities(self):
        response=self.command.post("/api/commands/orders",json={"items":[{"id":1,"quantity":1},{"id":1,"quantity":1}]})
        self.assertEqual(response.status_code,409)
        for invalid in [0,-1,True,"1",1.5]:
            response=self.command.post("/api/commands/orders",json={"items":[{"id":1,"quantity":invalid}]})
            self.assertEqual(response.status_code,400)
        self.assertEqual(self.stock(),(1,1))

    def test_worker_failure_rolls_back_projection_and_event(self):
        self.command.post("/api/commands/products/1/price",json={"value":55000})
        original=worker.project_product
        def fail_after_update(database,product_id):
            original(database,product_id)
            raise RuntimeError("simulated failure")
        with patch.object(worker,"project_product",fail_after_update):
            with self.assertRaises(RuntimeError):worker.process_one()
        self.assertEqual(self.command.get("/api/demo/write").json["pending"],1)
        self.assertEqual(self.query.get("/api/demo/read").json["products"][0]["price"],61990)
        self.assertEqual(self.drain(),1)
        self.assertEqual(self.query.get("/api/demo/read").json["products"][0]["price"],55000)

    def test_benchmark_identical_queries(self):
        result=measure(4)
        self.assertTrue(result["identical"])
        self.assertEqual(result["products"],200)
        self.assertEqual(result["reviews"],1000)

    def test_multi_item_order_projection(self):
        response=self.command.post("/api/commands/orders",json={"items":[{"id":1,"quantity":1},{"id":2,"quantity":2}]})
        self.assertEqual(response.status_code,201)
        self.assertEqual(response.json["total"],61990+2*27990)
        self.assertEqual(self.drain(),2)
        orders=self.query.get("/api/query/orders").json["items"]
        self.assertEqual(len(orders),1)
        self.assertEqual(orders[0]["quantity"],3)


if __name__=="__main__":
    unittest.main()
