import pytest
from fastapi.testclient import TestClient

from search_engine.config import Settings
from search_engine.interfaces.api import create_app


def test_shared_http_workflow(tmp_path):
    app = create_app(Settings(database=tmp_path / "api.sqlite3", _env_file=None))
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/docs").status_code == 200
        assert client.get("/assets/icons/search.svg").status_code == 200
        created = client.post(
            "/api/v1/documents", json={"title": "First", "text": "Python testing"}
        ).json()
        document_id = created["id"]
        result = client.post(
            "/api/v1/search", json={"query": "python testing", "mode": "and"}
        ).json()
        assert result["items"][0]["document_id"] == document_id
        assert client.get(f"/api/v1/documents/{document_id}?query=python").json()["highlights"]
        client.put(f"/api/v1/documents/{document_id}", json={"title": "First", "text": "changed"})
        assert client.post("/api/v1/search", json={"query": "python"}).json()["total"] == 0
        client.delete(f"/api/v1/documents/{document_id}")
        assert client.get(f"/api/v1/documents/{document_id}").status_code == 404
        assert client.get("/api/v1/activities").json()["total"] >= 4


def test_upload_and_validation(tmp_path):
    app = create_app(Settings(database=tmp_path / "upload.sqlite3", _env_file=None))
    with TestClient(app) as client:
        assert (
            client.post(
                "/api/v1/documents/upload", files={"file": ("sample.txt", b"hello")}
            ).status_code
            == 201
        )
        assert client.post("/api/v1/search", json={"query": "..."}).status_code == 422
        error = client.post("/api/v1/documents/upload", files={"file": ("x.bin", b"hello")}).json()
        assert error["error_code"] == "unsupported_format"


def test_activity_clear_and_invalid_membership(tmp_path):
    app = create_app(Settings(database=tmp_path / "activity.sqlite3", _env_file=None))
    with TestClient(app) as client:
        document = client.post("/api/v1/documents", json={"title": "A", "text": "word"}).json()
        collection = client.post("/api/v1/collections", json={"name": "Web", "type": "web"}).json()
        response = client.put(f"/api/v1/collections/{collection['id']}/documents/{document['id']}")
        assert response.status_code == 409
        assert response.json()["error_code"] == "constraint_violation"
        assert client.delete("/api/v1/activities").status_code == 204
        assert client.get("/api/v1/activities").json()["total"] == 0


def test_api_restart_preserves_shared_data(tmp_path):
    settings = Settings(database=tmp_path / "restart.sqlite3", _env_file=None)
    with TestClient(create_app(settings)) as client:
        document = client.post(
            "/api/v1/documents", json={"title": "Persistent", "text": "restart evidence"}
        ).json()
        collection = client.post(
            "/api/v1/collections", json={"name": "Persistent", "type": "local"}
        ).json()
        client.put(f"/api/v1/collections/{collection['id']}/documents/{document['id']}")

    with TestClient(create_app(settings)) as client:
        result = client.post(
            "/api/v1/search",
            json={
                "query": "evidence",
                "collections": [collection["id"]],
                "generate_answer": False,
            },
        ).json()
        assert [item["document_id"] for item in result["items"]] == [document["id"]]
        assert client.get(f"/api/v1/documents/{document['id']}").json()["text"] == (
            "restart evidence"
        )
        added = client.post("/api/v1/documents", json={"title": "Next", "text": "new"}).json()
        assert added["id"] > document["id"]
        missing = client.get("/api/v1/operations/999999")
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "not_found"


def test_process_lock_is_released_after_worker_failure(tmp_path, monkeypatch):
    import asyncio

    from filelock import FileLock

    from search_engine.application.worker import MaintenanceWorker

    async def fail_worker(self):
        raise RuntimeError("Injected worker failure")

    monkeypatch.setattr(MaintenanceWorker, "run", fail_worker)
    settings = Settings(database=tmp_path / "lock.sqlite3", _env_file=None)
    app = create_app(settings)

    async def exercise_lifespan():
        with pytest.raises(RuntimeError, match="worker failure"):
            async with app.router.lifespan_context(app):
                await asyncio.sleep(0)

    asyncio.run(exercise_lifespan())
    with FileLock(str(settings.database) + ".lock", timeout=0):
        pass


def test_api_import_has_no_storage_side_effect(tmp_path, monkeypatch):
    import importlib

    import search_engine.interfaces.api as module

    target = tmp_path / "must-not-exist.sqlite3"
    monkeypatch.setenv("SEARCH_DATABASE", str(target))
    importlib.reload(module)
    assert not target.exists()
