import logging
import time

from actions import action
from database import connect
from outreach import deliver

logger = logging.getLogger(__name__)


def tick():
    with connect() as db:
        case = db.execute("""SELECT * FROM cases WHERE success IS NULL AND stage<4 AND failures<5 AND due<=now()
             ORDER BY due,id LIMIT 1 FOR UPDATE SKIP LOCKED""").fetchone()
        if not case:
            return False
        try:
            with db.transaction():
                return process(db, case)
        except Exception:
            logger.exception("Failed case %s", case["id"])
            db.execute(
                """UPDATE cases SET failures=failures+1,
                due=now()+interval '5 minutes' WHERE id=%s""",
                (case["id"],),
            )
            return True


def process(db, case):
    result = case["result"]
    if case["stage"] == 0 and not result:
        try:
            result = action(case)
        except (OSError, ValueError, KeyError):
            result = "Search unavailable. Try the manual search link."
    status = case["mail_status"]
    if case["recipient"] and (
        not status or status.startswith("Accepted") or status == "Retrying"
    ):
        status = deliver(case, result)
        if status is None and case["attempts"] < 2:
            db.execute(
                """UPDATE cases SET result=%s,attempts=attempts+1,mail_status='Retrying',
                    due=now()+interval '15 minutes' WHERE id=%s""",
                (result, case["id"]),
            )
            return True
        status = status or "Email failed"
    db.execute(
        """UPDATE cases SET result=%s,stage=stage+1,due=now()+interval '24 hours',
                     mail_status=%s,attempts=0 WHERE id=%s""",
        (result, status, case["id"]),
    )
    return True


def worker():
    while True:
        try:
            if tick():
                continue
        except Exception:
            logger.exception("Database unavailable, retrying")
        time.sleep(5)


if __name__ == "__main__":
    worker()
