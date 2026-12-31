import os
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from database import connect, pool
from server import app, setup
from worker import tick


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Requires isolated PostgreSQL")
class DatabaseTest(unittest.TestCase):
    def test_concurrency(self):
        schema = "test_" + secrets.token_hex(8)
        import psycopg
        from psycopg.conninfo import make_conninfo

        url = os.environ["TEST_DATABASE_URL"]
        with psycopg.connect(url, autocommit=True) as admin:
            admin.execute("CREATE SCHEMA " + schema)
            try:
                with patch.dict(
                    os.environ,
                    DATABASE_URL=make_conninfo(url, options="-csearch_path=" + schema),
                ):
                    setup()
                    setup()
                    with app.test_client() as client:
                        account = {
                            "username": "pilot",
                            "password": secrets.token_hex(16),
                        }
                        self.assertEqual(
                            client.post("/api/auth/register", json=account).status_code,
                            200,
                        )
                        self.assertTrue(client.get("/api/cases").json["signedIn"])
                        client.post("/api/auth/logout", json={})
                        self.assertEqual(client.get("/api/cases").status_code, 401)
                        self.assertEqual(
                            client.post("/api/auth/login", json=account).status_code,
                            200,
                        )
                        self.cookie = client.get_cookie("__Host-community").value
                    with patch("server.limit"):
                        self.exercise()
            finally:
                pool().close()
                pool.cache_clear()
                admin.execute("DROP SCHEMA " + schema + " CASCADE")

    def exercise(self):
        headers = {"Authorization": secrets.token_hex(32)}
        other = {"Authorization": secrets.token_hex(32)}

        def submit(i):
            with app.test_client() as client:
                client.set_cookie("__Host-community", self.cookie)
                response = client.post(
                    "/api/cases",
                    headers={**headers, "Idempotency-Key": str(i)},
                    json={"area": "Food", "details": "vegetable lunch", "number": 40},
                )
                self.assertEqual(response.status_code, 200)

        with ThreadPoolExecutor(12) as threads:
            list(threads.map(submit, list(range(100)) * 2))
            with (
                patch("worker.action", side_effect=RuntimeError("simulated")),
                self.assertLogs(level="ERROR"),
            ):
                self.assertTrue(tick())
            with connect() as db:
                self.assertEqual(
                    db.execute("UPDATE cases SET due=now() WHERE failures=1").rowcount,
                    1,
                )
            self.assertEqual(sum(threads.map(lambda _: tick(), range(120))), 100)
            with connect() as db:
                ids = [
                    r["id"] for r in db.execute("SELECT id FROM cases WHERE stage=1")
                ]
            self.assertEqual(len(ids), 100)
            with app.test_client() as client:
                client.set_cookie("__Host-community", self.cookie)
                page = client.get("/api/cases", headers=headers).json
                self.assertEqual(len(page["records"]), 25)
                self.assertTrue(page["more"])
                events = client.get("/api/events/" + str(ids[0])).json
                self.assertTrue(
                    {"created", "processed"}.issubset({row["event"] for row in events})
                )

                client.delete_cookie("__Host-community")
                self.assertEqual(
                    client.get("/api/events/" + str(ids[0]), headers=other).json, []
                )
                self.assertFalse(
                    client.get("/api/cases", headers=other).json["records"]
                )
                self.assertEqual(
                    client.post(
                        "/api/outcome/" + str(ids[0]),
                        headers=other,
                        json={"success": True},
                    ).status_code,
                    409,
                )

            def outcome(i):
                with app.test_client() as client:
                    client.set_cookie("__Host-community", self.cookie)
                    return client.post(
                        "/api/outcome/" + str(i),
                        headers=headers,
                        json={"success": i != ids[0]},
                    ).status_code

            codes = list(threads.map(outcome, ids * 2))
            self.assertEqual(codes.count(200), 100)
            self.assertEqual(codes.count(409), 100)
            with app.test_client() as client:
                stats = client.get("/api/cases", headers=other).json["stats"]
                self.assertEqual(sum(r["samples"] for r in stats), 100)
            self.assertTrue(tick())
            self.assertFalse(tick())
