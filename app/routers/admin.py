from fastapi import APIRouter, Depends, HTTPException, status
from collections import Counter
from app.dependencies import require_admin, User
from app.storage import get_storage

router = APIRouter(prefix="/admin", tags=["admin"])

@router.get("/stats")
def get_stats(
    admin: User = Depends(require_admin),
    storage=Depends(get_storage)
):
    tasks = storage.get_all_tasks()
    by_status = Counter([task.status for task in tasks])
    return {
        "total_tasks": len(tasks),
        "by_status": dict(by_status)
    }

@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def admin_delete_task(
    task_id: int,
    admin: User = Depends(require_admin),
    storage=Depends(get_storage)
):
    task = storage.get_by_id(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    storage.delete(task_id)