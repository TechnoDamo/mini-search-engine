"""Persistent maintenance use cases through an injected operation repository.

OperationService wraps an OperationStore and exposes enqueue, claim, cancel,
complete and publish_running. Actual queue state transitions (atomic status
changes, recovery) live in the store; this service adds no additional logic.
"""

from search_engine.application.contracts import OperationStore


class OperationService:
    """Expose queue operations while storage owns atomic transition transactions."""

    def __init__(self, repository: OperationStore):
        self.repository = repository

    def recover(self):
        self.repository.recover()

    def enqueue(self, type: str, parameters: dict):
        return self.repository.enqueue(type, parameters)

    def list(self, limit: int = 50, offset: int = 0):
        return self.repository.list(limit, offset)

    def claim(self):
        return self.repository.claim()

    def cancel(self, operation_id: int):
        self.repository.cancel(operation_id)

    def get(self, operation_id: int):
        return self.repository.get(operation_id)

    def complete(self, operation_id, callback=None, error=None, stopping=False, cleanup=None):
        return self.repository.complete(operation_id, callback, error, stopping, cleanup)

    def publish_running(self, operation_id, callback, stopping=False):
        return self.repository.publish_running(operation_id, callback, stopping)
