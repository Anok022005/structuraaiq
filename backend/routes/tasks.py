from fastapi import APIRouter, HTTPException, Depends
import json
from datetime import datetime, date
from typing import Optional
from backend.database import get_db
from backend.schemas import TaskCreate, TaskUpdate, ProgressLogCreate
from backend.ml.risk_engine import risk_engine
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/tasks", tags=["Tasks"])


def _parse_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return datetime.strptime(str(val)[:10], "%Y-%m-%d").date()
    except Exception:
        return None


@router.get("")
def list_tasks(project_id: Optional[int] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()

    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        cursor.execute(
            """
            SELECT t.*, p.name as phase_name
            FROM tasks t
            LEFT JOIN phases p ON t.phase_id = p.id
            WHERE t.project_id = ?
            ORDER BY t.id ASC
            """,
            (project_id,),
        )
    else:
        if current_user["role"] == "super_admin":
            cursor.execute(
                """
                SELECT t.*, p.name as phase_name
                FROM tasks t
                LEFT JOIN phases p ON t.phase_id = p.id
                ORDER BY t.id ASC
                """
            )
        else:
            cursor.execute(
                """
                SELECT DISTINCT t.*, p.name as phase_name
                FROM tasks t
                LEFT JOIN phases p ON t.phase_id = p.id
                JOIN projects pr ON t.project_id = pr.id
                LEFT JOIN project_members pm ON pr.id = pm.project_id
                WHERE pr.owner_id = ? OR pm.user_id = ?
                ORDER BY t.id ASC
                """,
                (current_user["id"], current_user["id"]),
            )

    raw_tasks = cursor.fetchall()
    tasks = []
    for row in raw_tasks:
        task = dict(row)
        tid = task["id"]

        if isinstance(task.get("dependency_ids"), str):
            try:
                task["dependency_ids"] = json.loads(task["dependency_ids"])
            except Exception:
                task["dependency_ids"] = []

        cursor.execute(
            """
            SELECT risk_level, risk_score, rule_risk_level, delay_probability, predicted_delay_days, key_factors, recommended_actions, assessed_at
            FROM ai_risk_assessments
            WHERE task_id = ?
            ORDER BY id DESC LIMIT 1
            """,
            (tid,),
        )
        risk_row = cursor.fetchone()
        if risk_row:
            risk_dict = dict(risk_row)
            for jf in ("key_factors", "recommended_actions"):
                try:
                    risk_dict[jf] = json.loads(risk_dict[jf])
                except Exception:
                    pass
            task["ai_risk"] = risk_dict
        else:
            task["ai_risk"] = None

        cursor.execute("SELECT material_name, status, delay_days FROM materials WHERE task_id = ? LIMIT 1", (tid,))
        mat_row = cursor.fetchone()
        task["linked_material"] = dict(mat_row) if mat_row else None

        cursor.execute("SELECT required_qty, allocated_qty, status FROM resources WHERE task_id = ? LIMIT 1", (tid,))
        res_row = cursor.fetchone()
        task["linked_resource"] = dict(res_row) if res_row else None

        tasks.append(task)

    conn.close()
    return tasks


@router.get("/cpm/{project_id}")
def compute_critical_path(project_id: int, current_user: dict = Depends(get_current_user)):
    """
    Computes Critical Path Method (CPM) forward and backward passes (ES, EF, LS, LF, Total Float)
    across all tasks in the project DAG.
    """
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, planned_duration_days, dependency_ids, progress_percent FROM tasks WHERE project_id = ? ORDER BY id ASC", (project_id,))
    rows = [dict(r) for r in cursor.fetchall()]
    conn.close()

    if not rows:
        return {"project_id": project_id, "project_duration_days": 0, "tasks": []}

    nodes = {}
    for r in rows:
        deps = r.get("dependency_ids") or []
        if isinstance(deps, str):
            try:
                deps = json.loads(deps)
            except Exception:
                deps = []
        nodes[r["id"]] = {
            "id": r["id"],
            "title": r["title"],
            "duration": max(1, int(r.get("planned_duration_days") or 1)),
            "deps": [d for d in deps if d != r["id"]],
            "children": [],
            "es": 0,
            "ef": 0,
            "ls": 0,
            "lf": 0,
            "float": 0,
            "is_critical": False,
        }

    for nid, n in nodes.items():
        n["deps"] = [d for d in n["deps"] if d in nodes]
        for d in n["deps"]:
            nodes[d]["children"].append(nid)

    # Topological order (Kahn's algorithm)
    in_degree = {nid: len(n["deps"]) for nid, n in nodes.items()}
    queue = [nid for nid, deg in in_degree.items() if deg == 0]
    topo_order = []
    while queue:
        curr = queue.pop(0)
        topo_order.append(curr)
        for ch in nodes[curr]["children"]:
            in_degree[ch] -= 1
            if in_degree[ch] == 0:
                queue.append(ch)

    if len(topo_order) < len(nodes):
        # Fallback if a cycle exists
        topo_order = list(nodes.keys())

    # Forward pass
    for nid in topo_order:
        n = nodes[nid]
        n["es"] = max([nodes[d]["ef"] for d in n["deps"]], default=0)
        n["ef"] = n["es"] + n["duration"]

    project_duration = max((n["ef"] for n in nodes.values()), default=0)

    # Backward pass
    for nid in reversed(topo_order):
        n = nodes[nid]
        if not n["children"]:
            n["lf"] = project_duration
        else:
            n["lf"] = min(nodes[ch]["ls"] for ch in n["children"])
        n["ls"] = n["lf"] - n["duration"]
        n["float"] = n["ls"] - n["es"]
        n["is_critical"] = n["float"] == 0

    return {
        "project_id": project_id,
        "project_duration_days": project_duration,
        "tasks": [nodes[nid] for nid in topo_order],
    }


@router.get("/logs/project/{project_id}")
def get_project_progress_logs(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT pl.*, t.title as task_title, t.status as task_status
        FROM progress_logs pl
        JOIN tasks t ON pl.task_id = t.id
        WHERE t.project_id = ?
        ORDER BY pl.log_date DESC, pl.id DESC
        LIMIT 50
        """,
        (project_id,),
    )
    logs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return logs


@router.get("/{task_id}")
def get_task(task_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT t.*, p.name as phase_name FROM tasks t LEFT JOIN phases p ON t.phase_id = p.id WHERE t.id = ?", (task_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")

    task = dict(row)
    verify_project_access(conn, current_user, task["project_id"], write=False)

    if isinstance(task.get("dependency_ids"), str):
        try:
            task["dependency_ids"] = json.loads(task["dependency_ids"])
        except Exception:
            task["dependency_ids"] = []

    cursor.execute("SELECT * FROM ai_risk_assessments WHERE task_id = ? ORDER BY id DESC LIMIT 1", (task_id,))
    risk_row = cursor.fetchone()
    if risk_row:
        risk_dict = dict(risk_row)
        try:
            risk_dict["key_factors"] = json.loads(risk_dict["key_factors"])
            risk_dict["recommended_actions"] = json.loads(risk_dict["recommended_actions"])
        except Exception:
            pass
        task["ai_risk"] = risk_dict

    conn.close()
    return task


@router.post("")
def create_task(
    data: TaskCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    ps = _parse_date(data.planned_start)
    pe = _parse_date(data.planned_end)
    if not ps or not pe or pe < ps:
        raise HTTPException(status_code=400, detail="Valid planned start and end dates are required (end >= start).")

    duration = max(1, (pe - ps).days or data.planned_duration_days)
    conn = get_db()
    verify_project_access(conn, current_user, data.project_id, write=True)
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO tasks (
                project_id, phase_id, title, description, planned_start, planned_end,
                planned_duration_days, planned_cost, priority, assigned_to_role,
                assigned_team, is_milestone, is_critical_path, dependency_ids, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Not Started')
            """,
            (
                data.project_id,
                data.phase_id,
                data.title.strip(),
                data.description,
                data.planned_start,
                data.planned_end,
                duration,
                data.planned_cost,
                data.priority,
                data.assigned_to_role,
                data.assigned_team,
                data.is_milestone,
                data.is_critical_path,
                json.dumps(data.dependency_ids),
            ),
        )
        tid = cursor.lastrowid

        # Run initial AI assessment
        task_dict = {
            "id": tid,
            "title": data.title,
            "planned_start": data.planned_start,
            "planned_end": data.planned_end,
            "planned_duration_days": duration,
            "planned_cost": data.planned_cost,
            "actual_cost": 0.0,
            "progress_percent": 0.0,
            "is_critical_path": data.is_critical_path,
        }
        assess = risk_engine.assess_risk(task_dict)
        cursor.execute(
            """
            INSERT INTO ai_risk_assessments (
                task_id, risk_level, risk_score, rule_risk_level,
                delay_probability, predicted_delay_days, key_factors, recommended_actions
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tid,
                assess["risk_level"],
                assess["risk_score"],
                assess["rule_risk_level"],
                assess["delay_probability"],
                assess["predicted_delay_days"],
                json.dumps(assess["key_factors"]),
                json.dumps(assess["recommended_actions"]),
            ),
        )
        conn.commit()
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=400, detail=str(e))

    cursor.execute("SELECT * FROM tasks WHERE id = ?", (tid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.put("/{task_id}")
def update_task(
    task_id: int,
    data: TaskUpdate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM tasks WHERE id = ?", (task_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)

    updates = []
    params = []
    for k, v in data.model_dump(exclude_unset=True).items():
        if k == "dependency_ids":
            updates.append("dependency_ids = ?")
            params.append(json.dumps(v))
        else:
            updates.append(f"{k} = ?")
            params.append(v)

    if updates:
        params.append(task_id)
        cursor.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()

    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM tasks WHERE id = ?", (task_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)

    cursor.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_task_id": task_id}


@router.post("/{task_id}/progress")
def log_task_progress(
    task_id: int,
    log: ProgressLogCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    task = cursor.fetchone()
    if not task:
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")

    verify_project_access(conn, current_user, task["project_id"], write=True)

    reporter = log.reported_by or current_user["full_name"]
    cursor.execute(
        """
        INSERT INTO progress_logs (
            task_id, log_date, reported_progress, daily_notes,
            weather_delay_hours, manpower_shortage, material_delayed, reported_by
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            task_id,
            log.log_date,
            log.reported_progress,
            log.daily_notes,
            log.weather_delay_hours,
            log.manpower_shortage,
            log.material_delayed,
            reporter,
        ),
    )

    new_status = "Completed" if log.reported_progress >= 100.0 else ("In Progress" if log.reported_progress > 0 else "Not Started")
    cursor.execute("UPDATE tasks SET progress_percent = ?, status = ? WHERE id = ?", (log.reported_progress, new_status, task_id))
    conn.commit()

    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    updated_task = dict(cursor.fetchone())

    cursor.execute("SELECT delay_days FROM materials WHERE task_id = ? ORDER BY delay_days DESC LIMIT 1", (task_id,))
    mat = cursor.fetchone()
    updated_task["material_delay_days"] = mat["delay_days"] if mat else (2 if log.material_delayed else 0)

    cursor.execute("SELECT required_qty, allocated_qty FROM resources WHERE task_id = ? LIMIT 1", (task_id,))
    res = cursor.fetchone()
    updated_task["required_workers"] = res["required_qty"] if res else 6
    updated_task["allocated_workers"] = max(1, res["allocated_qty"] - 2) if (res and log.manpower_shortage) else (res["allocated_qty"] if res else 6)
    updated_task["weather_delay_hours"] = log.weather_delay_hours

    assessment = risk_engine.assess_risk(updated_task)
    cursor.execute(
        """
        INSERT INTO ai_risk_assessments (
            task_id, risk_level, risk_score, rule_risk_level,
            delay_probability, predicted_delay_days, key_factors, recommended_actions
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            task_id,
            assessment["risk_level"],
            assessment["risk_score"],
            assessment["rule_risk_level"],
            assessment["delay_probability"],
            assessment["predicted_delay_days"],
            json.dumps(assessment["key_factors"]),
            json.dumps(assessment["recommended_actions"]),
        ),
    )

    if assessment["risk_level"] == "High":
        cursor.execute(
            """
            INSERT INTO notifications (user_id, title, message, category, is_read)
            VALUES (?, ?, ?, 'Risk', 0)
            """,
            (
                current_user["id"],
                f"High Delay Risk: {updated_task['title']}",
                f"Risk Score {assessment['risk_score']}/100 ({assessment['predicted_delay_days']}d est. delay) after progress update.",
            ),
        )

    conn.commit()
    conn.close()

    return {
        "success": True,
        "new_progress": log.reported_progress,
        "new_status": new_status,
        "ai_risk_assessment": assessment,
    }
