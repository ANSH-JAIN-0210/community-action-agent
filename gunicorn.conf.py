import os
import threading

workers = int(os.getenv("WEB_CONCURRENCY", "2"))
threads = 4


def post_worker_init(worker):
    from database import pool
    from worker import worker as consume

    pool()
    for _ in range(int(os.getenv("JOB_THREADS", "1"))):
        threading.Thread(target=consume, daemon=True).start()
