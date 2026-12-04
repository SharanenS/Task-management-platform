import importlib


def test_worker_uses_dedicated_durable_json_queue_and_late_acknowledgement(monkeypatch):
    monkeypatch.setenv("JOBS_BROKER_URL", "amqp://test:test@report-broker:5672/dailygo_reports")
    worker = importlib.import_module("jobs.worker")
    assert worker.QUEUE == "dailygo.reports.v1"
    assert worker.app.conf.task_default_queue == worker.QUEUE
    assert worker.app.conf.accept_content == ["json"]
    assert worker.app.conf.task_acks_late and worker.app.conf.task_reject_on_worker_lost
    assert worker.app.conf.worker_prefetch_multiplier == 1
    assert worker.app.conf.broker_transport_options["confirm_publish"] is True
    assert worker.app.conf.task_time_limit < 60
    queue = worker.app.conf.task_queues[0]
    assert queue.durable and queue.exchange.durable
