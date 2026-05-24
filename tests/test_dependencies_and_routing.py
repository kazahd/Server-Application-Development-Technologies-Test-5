import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.storage import get_storage

@pytest.fixture
def client():
    storage = get_storage()
    storage.clear()
    return TestClient(app)

def test_users_me(client):
    response = client.get("/users/me", headers={"X-User-Id": "42", "X-User-Role": "admin"})
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 42
    assert data["role"] == "admin"

def test_users_me_no_header(client):
    response = client.get("/users/me")
    assert response.status_code == 401

def test_admin_stats_regular_user(client):
    response = client.get("/admin/stats", headers={"X-User-Id": "10", "X-User-Role": "user"})
    assert response.status_code == 403

def test_admin_stats_admin(client):
    client.post("/tasks", json={"title": "Task1", "status": "todo", "priority": 3}, headers={"X-User-Id": "1"})
    client.post("/tasks", json={"title": "Task2", "status": "done", "priority": 5}, headers={"X-User-Id": "2"})
    
    response = client.get("/admin/stats", headers={"X-User-Id": "99", "X-User-Role": "admin"})
    assert response.status_code == 200
    data = response.json()
    assert data["total_tasks"] == 2
    assert data["by_status"]["todo"] == 1
    assert data["by_status"]["done"] == 1

def test_regular_user_cannot_delete_others_task(client):
    create_resp = client.post("/tasks", json={"title": "Owners Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "10"})
    task_id = create_resp.json()["id"]
    
    response = client.delete(f"/tasks/{task_id}", headers={"X-User-Id": "20"})
    assert response.status_code == 404

def test_admin_can_delete_any_task(client):
    create_resp = client.post("/tasks", json={"title": "Someones Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "10"})
    task_id = create_resp.json()["id"]
    
    response = client.delete(f"/admin/tasks/{task_id}", headers={"X-User-Id": "99", "X-User-Role": "admin"})
    assert response.status_code == 204

def test_swagger_tags_present(client):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    tags = set()
    for path, methods in paths.items():
        for method, details in methods.items():
            if "tags" in details:
                tags.update(details["tags"])
    assert "tasks" in tags
    assert "users" in tags
    assert "admin" in tags