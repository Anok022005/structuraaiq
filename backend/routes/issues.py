from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from pydantic import BaseModel, Field
from backend.database import get_db
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/issues", tags=["Site Issues & Blockers"])


class SiteIssueCreate(BaseModel):
    project_id: int
    task_id: Optional[int] = None
    title: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    severity: str = "Medium"
    reported_by: Optional[str] = None


@router.get("")
def list_issues(project_id: Optional[int] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        cursor.execute(
            """
            SELECT si.*, p.name as project_name, t.title as task_title
            FROM site_issues si
            JOIN projects p ON si.project_id = p.id
            LEFT JOIN tasks t ON si.task_id = t.id
            WHERE si.project_id = ?
            ORDER BY si.id DESC
            """,
            (project_id,),
        )
    else:
        if current_user["role"] == "super_admin":
            cursor.execute("SELECT si.*, p.name as project_name, t.title as task_title FROM site_issues si JOIN projects p ON si.project_id = p.id LEFT JOIN tasks t ON si.task_id = t.id ORDER BY si.id DESC")
        else:
            cursor.execute(
                """
                SELECT DISTINCT si.*, p.name as project_name, t.title as task_title
                FROM site_issues si
                JOIN projects p ON si.project_id = p.id
                LEFT JOIN tasks t ON si.task_id = t.id
                LEFT JOIN project_members pm ON p.id = pm.project_id
                WHERE p.owner_id = ? OR pm.user_id = ?
                ORDER BY si.id DESC
                """,
                (current_user["id"], current_user["id"]),
            )
    issues = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return issues


@router.post("")
def report_issue(
    data: SiteIssueCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, data.project_id, write=True)
    cursor = conn.cursor()
    reporter = data.reported_by or current_user["full_name"]
    cursor.execute(
        """
        INSERT INTO site_issues (project_id, task_id, title, description, severity, status, reported_by)
        VALUES (?, ?, ?, ?, ?, 'Open', ?)
        """,
        (data.project_id, data.task_id, data.title.strip(), data.description, data.severity, reporter),
    )
    iid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM site_issues WHERE id = ?", (iid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.put("/{issue_id}/status")
def update_issue_status(
    issue_id: int,
    status: str,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    if status not in ("Open", "In Progress", "Resolved"):
        raise HTTPException(status_code=400, detail="Invalid issue status.")
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM site_issues WHERE id = ?", (issue_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Issue not found")
    verify_project_access(conn, current_user, row["project_id"], write=True)
    cursor.execute("UPDATE site_issues SET status = ? WHERE id = ?", (status, issue_id))
    conn.commit()
    conn.close()
    return {"success": True, "new_status": status}


@router.delete("/{issue_id}")
def delete_issue(
    issue_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM site_issues WHERE id = ?", (issue_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Issue not found")
    verify_project_access(conn, current_user, row["project_id"], write=True)
    cursor.execute("DELETE FROM site_issues WHERE id = ?", (issue_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_issue_id": issue_id}
