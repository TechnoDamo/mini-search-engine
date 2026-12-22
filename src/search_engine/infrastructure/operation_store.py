"""Persistent operation queue with transactional claims and restart recovery.

SQLiteOperationStore serializes queue state transitions within SQLite write
transactions. Recovery on startup sets running/cancelling operations to
interrupted. Claim picks the oldest queued row; cancel checks current status
atomically; complete checks for cancellation before applying the callback.
"""

import json
from dataclasses import asdict

from search_engine.domain.models import AppError, Operation, OperationStatus, OperationType
from search_engine.infrastructure.database import Database, SQLiteUnitOfWork, utcnow
from search_engine.infrastructure.repositories import activity, lookup


class SQLiteOperationStore:
    """Serialize queue state transitions with SQLite write transactions."""

    def __init__(self, database: Database, queue_capacity: int = 50):
        self.queue_capacity = queue_capacity
        self.database = database

    def recover(self) -> None:
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            c.execute(
                "UPDATE history_operations SET status_id=?,finished_at=? WHERE status_id IN (?,?)",
                (
                    lookup(c, "history_operation_statuses", "interrupted"),
                    utcnow(),
                    lookup(c, "history_operation_statuses", "running"),
                    lookup(c, "history_operation_statuses", "cancelling"),
                ),
            )

    def enqueue(self, type: str, parameters: dict) -> dict:
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            queued = lookup(c, "history_operation_statuses", "queued")
            if (
                c.execute(
                    "SELECT COUNT(*) FROM history_operations WHERE status_id=?", (queued,)
                ).fetchone()[0]
                >= self.queue_capacity
            ):
                raise AppError("queue_full", "Maintenance queue is full", 409)
            cursor = c.execute(
                "INSERT INTO history_operations(type_id,status_id,parameters_json,created_at) VALUES(?,?,?,?)",
                (
                    lookup(c, "history_operation_types", type),
                    queued,
                    json.dumps(parameters),
                    utcnow(),
                ),
            )
            return {"operation_id": cursor.lastrowid, "status": "queued"}

    def list(self, limit: int = 50, offset: int = 0) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            c = uow.connection
            rows = c.execute(
                "SELECT o.*,s.name AS status,t.name AS type FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id JOIN history_operation_types t ON t.id=o.type_id ORDER BY o.id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
            return {
                "items": [dict(row) for row in rows],
                "total": c.execute("SELECT COUNT(*) FROM history_operations").fetchone()[0],
                "limit": limit,
                "offset": offset,
            }

    def claim(self) -> dict | None:
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            row = c.execute(
                "SELECT o.*,t.name AS type FROM history_operations o JOIN history_operation_types t ON t.id=o.type_id WHERE status_id=? ORDER BY created_at,id LIMIT 1",
                (lookup(c, "history_operation_statuses", "queued"),),
            ).fetchone()
            if row is None:
                return None
            c.execute(
                "UPDATE history_operations SET status_id=?,started_at=? WHERE id=?",
                (lookup(c, "history_operation_statuses", "running"), utcnow(), row["id"]),
            )
            return dict(row)

    def cancel(self, operation_id: int) -> None:
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            row = c.execute(
                "SELECT s.name FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id WHERE o.id=?",
                (operation_id,),
            ).fetchone()
            if row is None:
                raise AppError("not_found", "Operation not found", 404)
            if row[0] not in {"queued", "running", "cancelling"}:
                raise AppError("operation_finished", "Operation has already finished", 409)
            status = "cancelled" if row[0] == "queued" else "cancelling"
            c.execute(
                "UPDATE history_operations SET status_id=?,finished_at=CASE WHEN ?='cancelled' THEN ? ELSE finished_at END WHERE id=?",
                (lookup(c, "history_operation_statuses", status), status, utcnow(), operation_id),
            )
            activity(c, "cancel", {"operation_id": operation_id}, operation_id)

    def get(self, operation_id: int) -> dict:
        with SQLiteUnitOfWork(self.database, False) as uow:
            row = uow.connection.execute(
                "SELECT o.*,s.name AS status,t.name AS type FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id JOIN history_operation_types t ON t.id=o.type_id WHERE o.id=?",
                (operation_id,),
            ).fetchone()
            if not row:
                raise AppError("not_found", "Operation not found", 404)
            return {
                **dict(row),
                **asdict(
                    Operation(row["id"], OperationType(row["type"]), OperationStatus(row["status"]))
                ),
            }

    def complete(self, operation_id, callback=None, error=None, stopping=False, cleanup=None):
        with SQLiteUnitOfWork(self.database) as uow:
            c = uow.connection
            row = c.execute(
                "SELECT s.name FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id WHERE o.id=?",
                (operation_id,),
            ).fetchone()
            cancelled = stopping or row[0] == "cancelling"
            status = "cancelled" if cancelled else "failed" if error else "completed"
            result = callback(c) if callback and not cancelled and not error else {}
            if cleanup:
                cleanup(c, status)
            c.execute(
                "UPDATE history_operations SET status_id=?,progress=?,result_json=?,report_json=?,finished_at=? WHERE id=?",
                (
                    lookup(c, "history_operation_statuses", status),
                    1 if status == "completed" else 0,
                    json.dumps(result),
                    json.dumps({"error": error} if error else result),
                    utcnow(),
                    operation_id,
                ),
            )
            activity(c, "refresh", {"operation_id": operation_id, "status": status}, operation_id)
            return status

    def publish_running(self, operation_id, callback, stopping=False):
        with SQLiteUnitOfWork(self.database) as uow:
            status = uow.connection.execute(
                "SELECT s.name FROM history_operations o JOIN history_operation_statuses s ON s.id=o.status_id WHERE o.id=?",
                (operation_id,),
            ).fetchone()[0]
            if stopping or status != "running":
                raise AppError("cancelled", "Operation cancelled")
            return callback(uow.connection)
