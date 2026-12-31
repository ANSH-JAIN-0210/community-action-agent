import os
from functools import lru_cache

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


@lru_cache
def pool():
    return ConnectionPool(
        os.getenv("PRIMARY_DATABASE_URL") or os.environ["DATABASE_URL"],
        open=True,
        min_size=1,
        max_size=int(os.getenv("DB_POOL_SIZE", "6")),
        timeout=8,
        kwargs={"row_factory": dict_row, "connect_timeout": 8},
        check=ConnectionPool.check_connection,
    )


def connect():
    return pool().connection()
