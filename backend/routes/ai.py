from fastapi import APIRouter, HTTPException, Depends
import json
from datetime import datetime
from backend.database import get_db
from backend.schemas import WhatIfRequest
from backend.ml.risk_engine import risk_engine
from backend.ml.what_if_simulator import WhatIfSimulator
from backend.ml.model_trainer import train_and_evaluate_models
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/ai", tags=["AI Risk Engine"])


def _hydrate_task_data(cursor, task_row):
    task = dict(task_row)
    tid = task["id"]

    if isinstance(task.get("dependency_ids"), str):
        try:
            task["dependency_ids"] = json.loads(task["dependency_ids"])
        except Exception:
            task["dependency_ids"] = []

    cursor.execute("SELECT delay_days FROM materials WHERE task_id = ? ORDER BY delay_days DESC LIMIT 1", (tid,))
    mat = cursor.fetchone()
    task["material_delay_days"] = mat["delay_days"] if mat else 0

    cursor.execute("SELECT required_qty, allocated_qty FROM resources WHERE task_id = ? LIMIT 1", (tid,))
    res = cursor.fetchone()
    task["required_workers"] = res["required_qty"] if res else 6
    task["allocated_workers"] = res["allocated_qty"] if res else 6

    cursor.execute("SELECT weather_delay_hours FROM progress_logs WHERE task_id = ? ORDER BY id DESC LIMIT 1", (tid,))
    log = cursor.fetchone()
    task["weather_delay_hours"] = log["weather_delay_hours"] if log else 0.0

    return task


@router.post("/analyze-task/{task_id}")
def analyze_task(task_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE id = ?", (task_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Task not found")

    verify_project_access(conn, current_user, row["project_id"], write=False)
    task = _hydrate_task_data(cursor, row)
    assessment = risk_engine.assess_risk(task)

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

    conn.commit()
    conn.close()

    return {"task_id": task_id, "title": task["title"], "assessment": assessment}


@router.post("/analyze-project/{project_id}")
def analyze_entire_project(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tasks WHERE project_id = ? ORDER BY id ASC", (project_id,))
    rows = cursor.fetchall()
    if not rows:
        conn.close()
        return {
            "project_id": project_id,
            "total_analyzed": 0,
            "high_risk_count": 0,
            "medium_risk_count": 0,
            "low_risk_count": 0,
            "smart_priority_list": [],
            "recommended_first_focus": None,
        }

    results = []
    for r in rows:
        task = _hydrate_task_data(cursor, r)
        tid = task["id"]
        assessment = risk_engine.assess_risk(task)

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

        results.append(
            {
                "task_id": tid,
                "title": task["title"],
                "progress_percent": task["progress_percent"],
                "status": task["status"],
                "is_critical_path": bool(task["is_critical_path"]),
                "is_milestone": bool(task["is_milestone"]),
                "assessment": assessment,
            }
        )

    conn.commit()
    conn.close()

    results.sort(
        key=lambda x: (
            2 if x["assessment"]["risk_level"] == "High" else (1 if x["assessment"]["risk_level"] == "Medium" else 0),
            x["assessment"]["risk_score"],
            1 if x["is_critical_path"] else 0,
        ),
        reverse=True,
    )

    high_risk_tasks = [r for r in results if r["assessment"]["risk_level"] == "High"]
    medium_risk_tasks = [r for r in results if r["assessment"]["risk_level"] == "Medium"]
    low_risk_tasks = [r for r in results if r["assessment"]["risk_level"] == "Low"]

    return {
        "project_id": project_id,
        "total_analyzed": len(results),
        "high_risk_count": len(high_risk_tasks),
        "medium_risk_count": len(medium_risk_tasks),
        "low_risk_count": len(low_risk_tasks),
        "smart_priority_list": results,
        "recommended_first_focus": high_risk_tasks[0] if high_risk_tasks else (results[0] if results else None),
    }


@router.get("/priority-list/{project_id}")
def get_priority_list(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT t.id, t.title, t.progress_percent, t.status, t.is_critical_path, t.is_milestone,
               a.risk_level, a.risk_score, a.predicted_delay_days, a.key_factors, a.recommended_actions, a.assessed_at
        FROM tasks t
        JOIN ai_risk_assessments a ON a.id = (
            SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1
        )
        WHERE t.project_id = ?
        ORDER BY a.risk_score DESC, t.is_critical_path DESC
        """,
        (project_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    list_items = []
    for r in rows:
        item = dict(r)
        for jf in ("key_factors", "recommended_actions"):
            try:
                item[jf] = json.loads(item[jf])
            except Exception:
                pass
        list_items.append(item)

    return list_items


@router.post("/what-if")
def run_what_if_analysis(req: WhatIfRequest, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    proj = verify_project_access(conn, current_user, req.project_id, write=False)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, title, planned_start, planned_end, planned_duration_days, dependency_ids, is_milestone, is_critical_path FROM tasks WHERE project_id = ?",
        (req.project_id,),
    )
    tasks = [dict(t) for t in cursor.fetchall()]

    # Compute realistic daily overhead rate from project budget & duration (or resource burn rate)
    cursor.execute("SELECT COALESCE(SUM(cost_per_day * allocated_qty), 0) as burn FROM resources WHERE project_id = ?", (req.project_id,))
    resource_burn = float(cursor.fetchone()["burn"] or 0.0)
    conn.close()

    if not tasks:
        raise HTTPException(status_code=404, detail="No tasks found for this project")

    daily_rate = resource_burn
    if daily_rate <= 0:
        try:
            ps = datetime.strptime(str(proj["planned_start_date"])[:10], "%Y-%m-%d").date()
            pe = datetime.strptime(str(proj["planned_end_date"])[:10], "%Y-%m-%d").date()
            proj_days = max(1, (pe - ps).days)
            daily_rate = (float(proj["budget"] or 0.0) / proj_days) * 0.15
        except Exception:
            daily_rate = 0.0

    simulation_result = WhatIfSimulator.simulate_delay(
        tasks=tasks,
        target_task_id=req.task_id,
        added_delay_days=req.additional_delay_days,
        daily_overhead_rate=daily_rate,
    )
    return simulation_result


@router.post("/retrain")
def retrain_model(current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"]))):
    metrics = train_and_evaluate_models()
    risk_engine._load_model()
    return {
        "success": True,
        "message": "AI Delay Risk Model retrained successfully",
        "metrics": metrics,
    }
