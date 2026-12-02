from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from backend.database import get_db
from backend.schemas import ResourceCreate
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/resources", tags=["Resources"])


@router.get("")
def list_resources(project_id: Optional[int] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        cursor.execute(
            """
            SELECT r.*, t.title as task_title
            FROM resources r
            LEFT JOIN tasks t ON r.task_id = t.id
            WHERE r.project_id = ?
            ORDER BY r.id ASC
            """,
            (project_id,),
        )
    else:
        if current_user["role"] == "super_admin":
            cursor.execute("SELECT r.*, t.title as task_title FROM resources r LEFT JOIN tasks t ON r.task_id = t.id ORDER BY r.id ASC")
        else:
            cursor.execute(
                """
                SELECT DISTINCT r.*, t.title as task_title
                FROM resources r
                LEFT JOIN tasks t ON r.task_id = t.id
                JOIN projects p ON r.project_id = p.id
                LEFT JOIN project_members pm ON p.id = pm.project_id
                WHERE p.owner_id = ? OR pm.user_id = ?
                ORDER BY r.id ASC
                """,
                (current_user["id"], current_user["id"]),
            )
    resources = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return resources


@router.post("")
def create_resource(
    data: ResourceCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, data.project_id, write=True)
    cursor = conn.cursor()
    status_val = data.status
    if data.allocated_qty < data.required_qty:
        ratio = data.allocated_qty / max(1, data.required_qty)
        status_val = "Critical Shortage" if ratio < 0.6 else "Shortage"

    cursor.execute(
        """
        INSERT INTO resources (
            project_id, task_id, resource_name, resource_type,
            allocated_qty, required_qty, unit, status, cost_per_day
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data.project_id,
            data.task_id,
            data.resource_name.strip(),
            data.resource_type,
            data.allocated_qty,
            data.required_qty,
            data.unit,
            status_val,
            data.cost_per_day,
        ),
    )
    rid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM resources WHERE id = ?", (rid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.delete("/{resource_id}")
def delete_resource(
    resource_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM resources WHERE id = ?", (resource_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Resource not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)
    cursor.execute("DELETE FROM resources WHERE id = ?", (resource_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_resource_id": resource_id}
