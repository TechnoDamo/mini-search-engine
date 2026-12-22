import pytest

from search_engine.application.operations import OperationService
from search_engine.domain.models import AppError
from search_engine.infrastructure.operation_store import SQLiteOperationStore


def test_fifo_cancel_and_restart(services):
    operations = OperationService(SQLiteOperationStore(services[-1]))
    first = operations.enqueue("rebuild", {})
    second = operations.enqueue("refresh", {})
    assert operations.claim()["id"] == first["operation_id"]
    operations.cancel(second["operation_id"])
    cancelled = operations.get(second["operation_id"])
    assert cancelled["status"] == "cancelled"
    assert cancelled["started_at"] is None and cancelled["finished_at"] is not None
    assert operations.claim() is None
    operations.recover()
    states = {row["id"]: row["status"] for row in operations.list()["items"]}
    assert states[first["operation_id"]] == "interrupted"
    assert states[second["operation_id"]] == "cancelled"
    with pytest.raises(AppError):
        operations.cancel(first["operation_id"])


def test_queue_capacity_and_completion_wins(services):
    from threading import Lock

    from search_engine.application.worker import MaintenanceWorker

    operations = OperationService(SQLiteOperationStore(services[-1], queue_capacity=1))
    first = operations.enqueue("rebuild", {})
    with pytest.raises(AppError, match="full"):
        operations.enqueue("rebuild", {})
    operations.claim()
    worker = MaintenanceWorker(operations, None, None, None, None, Lock())
    worker.finish(first["operation_id"], lambda c: {"documents": 0})
    with pytest.raises(AppError, match="finished"):
        operations.cancel(first["operation_id"])
    assert operations.get(first["operation_id"])["status"] == "completed"
