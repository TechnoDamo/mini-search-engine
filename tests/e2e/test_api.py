from fastapi.testclient import TestClient

from search_engine.config import Settings
from search_engine.interfaces.api import create_app


def test_shared_http_workflow(tmp_path):
    app = create_app(Settings(database=tmp_path / "api.sqlite3", _env_file=None))
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/docs").status_code == 200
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
