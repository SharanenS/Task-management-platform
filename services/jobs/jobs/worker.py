"""Dedicated Celery queue; business data is fetched through authorized domain APIs."""

import os
from pathlib import Path

from celery import Celery
from celery.signals import heartbeat_sent, worker_ready
from kombu import Exchange, Queue
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from taskspace_security.settings import SecuritySettings

from .domain import ReportJobs
from .source import ReportSource

QUEUE = "dailygo.reports.v1"
app = Celery("dailygo-reports", broker=os.environ["JOBS_BROKER_URL"])
app.conf.update(
    task_queues=(Queue(QUEUE, Exchange(QUEUE, durable=True), routing_key=QUEUE, durable=True),),
    task_default_queue=QUEUE,
    task_default_exchange=QUEUE,
    task_default_routing_key=QUEUE,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    task_store_errors_even_if_ignored=False,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=45,
    task_soft_time_limit=40,
    broker_connection_timeout=5,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"confirm_publish": True},
    task_publish_retry=False,
    task_default_delivery_mode="persistent",
    worker_send_task_events=False,
    task_send_sent_event=False,
)


@app.task(name="dailygo.report.generate", typing=True)
def generate(job_id):
    engine = create_engine(
        os.environ["JOBS_DATABASE_URL"], pool_pre_ping=True, hide_parameters=True
    )
    try:
        settings = SecuritySettings.from_environment()
        ReportJobs(sessionmaker(engine), ReportSource(settings.issuer)).execute(job_id)
    finally:
        engine.dispose()


@heartbeat_sent.connect
@worker_ready.connect
def heartbeat(**kwargs):
    Path("/tmp/dailygo-report-worker-heartbeat").touch()
