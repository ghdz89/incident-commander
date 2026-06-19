import json
import os
import pytest

os.environ.setdefault("TESTING", "1")

from app import app, db


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    """Point the DB at a temp file so each test starts clean."""
    import models
    test_db = str(tmp_path / "test_tasks.db")
    monkeypatch.setattr(models, "DB_PATH", test_db)
    db._init()
    yield
    if os.path.exists(test_db):
        os.remove(test_db)


@pytest.fixture
def client():
    """Return a Flask test client."""
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


# ── GET /tasks ────────────────────────────────────────────────────────────────

def test_list_empty(client):
    resp = client.get("/tasks")
    assert resp.status_code == 200
    assert json.loads(resp.data) == []


def test_list_returns_all(client):
    client.post("/tasks", json={"title": "Task A"})
    client.post("/tasks", json={"title": "Task B"})
    tasks = json.loads(client.get("/tasks").data)
    assert len(tasks) == 2


# ── POST /tasks ───────────────────────────────────────────────────────────────

def test_create_returns_201(client):
    resp = client.post("/tasks", json={"title": "Buy oat milk"})
    assert resp.status_code == 201
    task = json.loads(resp.data)
    assert task["title"] == "Buy oat milk"
    assert task["done"] is False


def test_create_missing_title_returns_422(client):
    assert client.post("/tasks", json={}).status_code == 422


def test_create_empty_title_returns_422(client):
    assert client.post("/tasks", json={"title": "  "}).status_code == 422


def test_create_title_too_long_returns_422(client):
    assert client.post("/tasks", json={"title": "x" * 201}).status_code == 422


def test_create_invalid_due_date_returns_422(client):
    assert client.post("/tasks", json={"title": "T", "due_date": "not-a-date"}).status_code == 422


def test_create_with_due_date(client):
    resp = client.post("/tasks", json={"title": "T", "due_date": "2099-12-31"})
    assert resp.status_code == 201
    assert json.loads(resp.data)["due_date"] == "2099-12-31"


# ── GET /tasks/:id ────────────────────────────────────────────────────────────

def test_get_task(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Walk dog"}).data)["id"]
    resp = client.get(f"/tasks/{task_id}")
    assert resp.status_code == 200
    assert json.loads(resp.data)["title"] == "Walk dog"


def test_get_nonexistent_returns_404(client):
    assert client.get("/tasks/9999").status_code == 404


# ── PATCH /tasks/:id ─────────────────────────────────────────────────────────

def test_update_done(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Walk dog"}).data)["id"]
    resp = client.patch(f"/tasks/{task_id}", json={"done": True})
    assert resp.status_code == 200
    assert json.loads(resp.data)["done"] is True


def test_update_title(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Old"}).data)["id"]
    resp = client.patch(f"/tasks/{task_id}", json={"title": "New"})
    assert resp.status_code == 200
    assert json.loads(resp.data)["title"] == "New"


def test_update_nonexistent_returns_404(client):
    assert client.patch("/tasks/9999", json={"done": True}).status_code == 404


def test_update_empty_title_returns_422(client):
    task_id = json.loads(client.post("/tasks", json={"title": "T"}).data)["id"]
    assert client.patch(f"/tasks/{task_id}", json={"title": ""}).status_code == 422


# ── DELETE /tasks/:id ─────────────────────────────────────────────────────────

def test_delete(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Temp"}).data)["id"]
    assert client.delete(f"/tasks/{task_id}").status_code == 204
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_delete_nonexistent_returns_404(client):
    assert client.delete("/tasks/9999").status_code == 404


# ── Soft-delete tests ────────────────────────────────────────────────────────


def test_soft_delete_sets_deleted_at(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Temp"}).data)["id"]
    assert client.delete(f"/tasks/{task_id}").status_code == 204
    row = db._conn().execute("SELECT deleted_at FROM tasks WHERE id = ?", (task_id,)).fetchone()
    assert row is not None
    assert row["deleted_at"] is not None


def test_soft_deleted_task_excluded_from_list(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Gone"}).data)["id"]
    client.delete(f"/tasks/{task_id}")
    tasks = json.loads(client.get("/tasks").data)
    assert all(t["id"] != task_id for t in tasks)


def test_soft_deleted_task_not_retrievable_by_id(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Gone"}).data)["id"]
    client.delete(f"/tasks/{task_id}")
    assert client.get(f"/tasks/{task_id}").status_code == 404


def test_double_soft_delete_returns_404(client):
    task_id = json.loads(client.post("/tasks", json={"title": "Gone"}).data)["id"]
    assert client.delete(f"/tasks/{task_id}").status_code == 204
    assert client.delete(f"/tasks/{task_id}").status_code == 404
