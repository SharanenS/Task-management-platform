"""A durable outbox recovers publication and interrupted execution without a new job."""

import os
import time
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from .publication import publish_one, recover
from .worker import QUEUE, app


def main():
    engine = create_engine(
        os.environ["JOBS_DATABASE_URL"], pool_pre_ping=True, hide_parameters=True
    )
    sessions = sessionmaker(engine)
    while True:
        try:
            now = datetime.now(UTC)
            recover(sessions, now)
            publish_one(
                sessions,
                lambda job_id: app.send_task(
                    "dailygo.report.generate",
                    args=[job_id],
                    task_id=job_id,
                    queue=QUEUE,
                    routing_key=QUEUE,
                    retry=False,
                ),
                now,
            )
            Path("/tmp/dailygo-report-publisher-heartbeat").touch()
        except Exception:
            # No broker URLs, job payloads, credentials or private source responses in logs.
            print("Report publication temporarily unavailable", flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()
