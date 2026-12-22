"""User-visible activity history, independent from diagnostic logging."""

from search_engine.application.contracts import ActivityStore


class ActivityService:
    """Read or clear persisted meaningful-action history without logging recursively."""

    def __init__(self, repository: ActivityStore):
        self.repository = repository

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        return self.repository.list(limit, offset)

    def clear(self) -> None:
        self.repository.clear()
