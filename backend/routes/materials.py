from fastapi import APIRouter, HTTPException, Depends
import json
from typing import Optional
from backend.database import get_db
from backend.schemas import MaterialCreate, MaterialUpdate
from backend.ml.risk_engine import risk_engine
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/materials", tags=["Materials"])


@router.get("")
def list_materials(project_id: Optional[int] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        cursor.execute(
            """
            SELECT m.*, t.title as task_title
            FROM materials m
            LEFT JOIN tasks t ON m.task_id = t.id
            WHERE m.project_id = ?
            ORDER BY m.id ASC
            """,
            (project_id,),
        )
    else:
        if current_user["role"] == "super_admin":
            cursor.execute("SELECT m.*, t.title as task_title FROM materials m LEFT JOIN tasks t ON m.task_id = t.id ORDER BY m.id ASC")
        else:
            cursor.execute(
                """
                SELECT DISTINCT m.*, t.title as task_title
                FROM materials m
                LEFT JOIN tasks t ON m.task_id = t.id
                JOIN projects p ON m.project_id = p.id
                LEFT JOIN project_members pm ON p.id = pm.project_id
                WHERE p.owner_id = ? OR pm.user_id = ?
                ORDER BY m.id ASC
                """,
                (current_user["id"], current_user["id"]),
            )
    materials = [dict(m) for m in cursor.fetchall()]
    conn.close()
    return materials


@router.post("")
def create_material(
    data: MaterialCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, data.project_id, write=True)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO materials (
            project_id, task_id, material_name, supplier, quantity, unit, unit_cost,
            required_date, expected_delivery_date, actual_delivery_date, status, delay_days, impact_level
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data.project_id,
            data.task_id,
            data.material_name.strip(),
            data.supplier,
            data.quantity,
            data.unit,
            data.unit_cost,
            data.required_date,
            data.expected_delivery_date,
            data.actual_delivery_date,
            data.status,
            data.delay_days,
            data.impact_level,
        ),
    )
    mid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM materials WHERE id = ?", (mid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.put("/{material_id}")
def update_material(
    material_id: int,
    data: MaterialUpdate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM materials WHERE id = ?", (material_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Material not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)

    updates = []
    params = []
    for k, v in data.model_dump(exclude_unset=True).items():
        updates.append(f"{k} = ?")
        params.append(v)

    if updates:
        params.append(material_id)
        cursor.execute(f"UPDATE materials SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()

    cursor.execute("SELECT * FROM materials WHERE id = ?", (material_id,))
    mat_dict = dict(cursor.fetchone())

    if mat_dict.get("task_id"):
        tid = mat_dict["task_id"]
        cursor.execute("SELECT * FROM tasks WHERE id = ?", (tid,))
        task_row = cursor.fetchone()
        if task_row:
            task_dict = dict(task_row)
            task_dict["material_delay_days"] = mat_dict.get("delay_days", 0)
            assessment = risk_engine.assess_risk(task_dict)
            cursor.execute(
                """
                INSERT INTO ai_risk_assessments (
                    task_id, risk_level, risk_score, rule_risk_level,
                    delay_probability, predicted_delay_days, key_factors, recommended_actions
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tid,
                    assessment["risk_level"],
                    assessment["risk_score"],
                    assessment["rule_risk_level"],
                    assessment["delay_probability"],
                    assessment["predicted_delay_days"],
                    json.dumps(assessment["key_factors"]),
                    json.dumps(assessment["recommended_actions"]),
                ),
            )
            conn.commit()

    conn.close()
    return mat_dict


@router.delete("/{material_id}")
def delete_material(
    material_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM materials WHERE id = ?", (material_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Material not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)
    cursor.execute("DELETE FROM materials WHERE id = ?", (material_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_material_id": material_id}
