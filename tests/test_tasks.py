import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.storage import get_storage, TaskStorage

@pytest.fixture
def client():
    storage = get_storage()
    storage.clear()
    return TestClient(app)

def test_create_task_success(client):
    response = client.post(
        "/tasks",
        json={"title": "Test Task", "description": "Test", "status": "todo", "priority": 3},
        headers={"X-User-Id": "10"}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Test Task"
    assert data["owner_id"] == 10
    assert "id" in data

def test_create_task_invalid_title_short(client):
    response = client.post(
        "/tasks",
        json={"title": "ab", "description": "Test", "status": "todo", "priority": 3},
        headers={"X-User-Id": "10"}
    )
    assert response.status_code == 422

def test_create_task_no_auth_header(client):
    response = client.post(
        "/tasks",
        json={"title": "Test Task", "description": "Test", "status": "todo", "priority": 3}
    )
    assert response.status_code == 401

def test_user_sees_only_own_tasks(client):
    client.post("/tasks", json={"title": "User10 Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "10"})
    client.post("/tasks", json={"title": "User20 Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "20"})
    
    response = client.get("/tasks", headers={"X-User-Id": "10"})
    tasks = response.json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "User10 Task"

def test_filter_by_status_and_priority(client):
    client.post("/tasks", json={"title": "Task A", "status": "todo", "priority": 2}, headers={"X-User-Id": "10"})
    client.post("/tasks", json={"title": "Task B", "status": "in_progress", "priority": 4}, headers={"X-User-Id": "10"})
    client.post("/tasks", json={"title": "Task C", "status": "todo", "priority": 5}, headers={"X-User-Id": "10"})
    
    response = client.get("/tasks?status=todo&min_priority=3", headers={"X-User-Id": "10"})
    tasks = response.json()
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Task C"

def test_update_status_success(client):
    create_resp = client.post("/tasks", json={"title": "Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "10"})
    task_id = create_resp.json()["id"]
    
    response = client.patch(f"/tasks/{task_id}/status", json={"status": "done"}, headers={"X-User-Id": "10"})
    assert response.status_code == 200
    assert response.json()["status"] == "done"

def test_get_others_task_404(client):
    create_resp = client.post("/tasks", json={"title": "Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "10"})
    task_id = create_resp.json()["id"]
    
    response = client.get(f"/tasks/{task_id}", headers={"X-User-Id": "20"})
    assert response.status_code == 404

def test_delete_task_success(client):
    create_resp = client.post("/tasks", json={"title": "Task", "status": "todo", "priority": 3}, headers={"X-User-Id": "10"})
    task_id = create_resp.json()["id"]
    
    response = client.delete(f"/tasks/{task_id}", headers={"X-User-Id": "10"})
    assert response.status_code == 204
    
    get_resp = client.get(f"/tasks/{task_id}", headers={"X-User-Id": "10"})
    assert get_resp.status_code == 404

def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}