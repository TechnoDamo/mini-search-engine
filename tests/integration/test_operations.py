import pytest

from search_engine.application.operations import OperationService
from search_engine.domain.models import AppError


def test_fifo_cancel_and_restart(services):
    operations = OperationService(services[-1])
    first = operations.enqueue("rebuild", {})
    second = operations.enqueue("refresh", {})
    assert operations.claim()["id"] == first["operation_id"]
    operations.cancel(second["operation_id"])
    assert operations.claim() is None
    operations.recover()
    states = {row["id"]: row["status"] for row in operations.list()["items"]}
    assert states[first["operation_id"]] == "interrupted"
    assert states[second["operation_id"]] == "cancelled"
    with pytest.raises(AppError):
        operations.cancel(first["operation_id"])
