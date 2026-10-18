"""Background worker. Run: python -m app.workers.runner   (Ctrl+C to stop)"""

import argparse
import logging
import time

from pymongo.database import Database

from app.core.logging import configure_logging
from app.database.connection import get_db
from app.workers import artifacts, ingestion, jobs

log = logging.getLogger("documind.worker")
HANDLERS = {"ingest": ingestion.process, "summary": artifacts.process,
            "comparison": artifacts.process, "extraction": artifacts.process}


def run_once(db: Database) -> int:
    """Process jobs until none are ready. Returns how many were handled."""
    handled = 0
    while job := jobs.claim(db):
        handler = HANDLERS.get(job["type"])
        if handler is None:
            jobs.fail(db, job, "UNKNOWN_JOB_TYPE", retryable=False)
        else:
            handler(db, job)
        handled += 1
    return handled


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="drain the queue and exit")
    parser.add_argument("--interval", type=float, default=2.0)
    args = parser.parse_args()
    configure_logging()
    db = get_db()
    log.info("worker started")
    while True:
        handled = run_once(db)
        if args.once:
            log.info(f"drained {handled} job(s)")
            return
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
