"""Run real SMS inference through the HTTP handlers and PostgreSQL queue in a private schema."""

import os
import secrets
import statistics
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import psycopg
from psycopg.conninfo import make_conninfo

from database import connect, pool
from server import app, setup
from worker import tick


def exercise(messages):
    def submit(text):
        start = time.monotonic()
        with app.test_client() as client:
            response = client.post(
                "/api/cases",
                json={"area": "Scams", "details": text, "number": 0},
                headers={"Authorization": secrets.token_hex(32)},
                environ_overrides={"REMOTE_ADDR": secrets.token_hex(12)},
            )
            assert response.status_code == 200, response.status_code
        return time.monotonic() - start

    start = time.monotonic()
    with ThreadPoolExecutor(24) as workers:
        durations = list(workers.map(submit, messages))
        submitted = time.monotonic()
        assert sum(workers.map(lambda _: tick(), messages)) == len(messages)
    with connect() as db:
        assert db.execute(
            "SELECT count(*) n FROM cases WHERE stage=1 AND result LIKE 'SMS model%%'"
        ).fetchone()["n"] == len(messages)
    print(
        "cases",
        len(messages),
        "submit seconds",
        submitted - start,
        "p95 ms",
        1000 * statistics.quantiles(durations, n=100)[94],
        "worker seconds",
        time.monotonic() - submitted,
    )


if __name__ == "__main__":
    with zipfile.ZipFile(sys.argv[1]) as archive:
        messages = [
            line.split("\t", 1)[1]
            for line in archive.read("SMSSpamCollection").decode().splitlines()
        ]
    schema = "load_" + secrets.token_hex(8)
    url = os.environ["TEST_DATABASE_URL"]
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute("CREATE SCHEMA " + schema)
        try:
            os.environ["DATABASE_URL"] = make_conninfo(
                url, options="-csearch_path=" + schema
            )
            setup()
            exercise(messages)
        finally:
            pool().close()
            admin.execute("DROP SCHEMA " + schema + " CASCADE")
