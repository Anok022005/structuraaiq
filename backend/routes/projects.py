from fastapi import APIRouter, HTTPException, Depends, Query
from datetime import datetime, timedelta, date
from typing import Optional
from backend.database import get_db
from backend.schemas import ProjectCreate, ProjectUpdate, ProjectMemberAdd
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def _parse_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return datetime.strptime(str(val)[:10], "%Y-%m-%d").date()
    except Exception:
        return None


@router.get("/dashboard/summary")
def get_portfolio_dashboard_summary(current_user: dict = Depends(get_current_user)):
    """
    Aggregates real portfolio-wide KPIs across all active (non-archived) projects
    accessible to the authenticated user. Returns 0s and empty lists when no data exists.
    """
    conn = get_db()
    cursor = conn.cursor()

    if current_user["role"] == "super_admin":
        cursor.execute("SELECT * FROM projects WHERE is_archived = 0 ORDER BY id ASC")
    else:
        cursor.execute(
            """
            SELECT DISTINCT p.* FROM projects p
            LEFT JOIN project_members pm ON p.id = pm.project_id
            WHERE p.is_archived = 0 AND (p.owner_id = ? OR pm.user_id = ?)
            ORDER BY p.id ASC
            """,
            (current_user["id"], current_user["id"]),
        )
    projects = [dict(p) for p in cursor.fetchall()]

    if not projects:
        conn.close()
        return {
            "total_projects": 0,
            "active_projects": 0,
            "completed_projects": 0,
            "delayed_projects": 0,
            "total_budget": 0.0,
            "actual_expenditure": 0.0,
            "remaining_budget": 0.0,
            "overall_progress": 0.0,
            "pending_tasks": 0,
            "critical_risks": 0,
            "upcoming_deadlines": [],
            "critical_risk_items": [],
        }

    proj_ids = [p["id"] for p in projects]
    placeholders = ",".join("?" for _ in proj_ids)
    today = date.today()
    horizon = today + timedelta(days=14)

    active_projects = sum(1 for p in projects if p["status"] in ("In Progress", "Planning", "Delayed", "On Hold"))
    completed_projects = sum(1 for p in projects if p["status"] == "Completed")
    delayed_projects = sum(
        1
        for p in projects
        if p["status"] == "Delayed"
        or (_parse_date(p["planned_end_date"]) and _parse_date(p["planned_end_date"]) < today and p["status"] != "Completed")
    )
    total_budget = round(sum(float(p["budget"] or 0.0) for p in projects), 2)

    cursor.execute(f"SELECT COALESCE(SUM(actual_amount), 0) as total_exp FROM expenses WHERE project_id IN ({placeholders})", proj_ids)
    actual_expenditure = round(float(cursor.fetchone()["total_exp"] or 0.0), 2)
    remaining_budget = round(total_budget - actual_expenditure, 2)

    cursor.execute(
        f"""
        SELECT t.*, p.name as project_name
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        WHERE t.project_id IN ({placeholders})
        ORDER BY t.planned_end ASC
        """,
        proj_ids,
    )
    all_tasks = [dict(t) for t in cursor.fetchall()]

    overall_progress = (
        round(sum(float(t["progress_percent"] or 0.0) for t in all_tasks) / len(all_tasks), 1)
        if all_tasks
        else 0.0
    )
    pending_tasks = sum(1 for t in all_tasks if t["status"] != "Completed" and float(t["progress_percent"] or 0.0) < 100.0)

    upcoming_deadlines = []
    for t in all_tasks:
        if t["status"] == "Completed":
            continue
        pend = _parse_date(t["planned_end"])
        if pend and pend <= horizon:
            upcoming_deadlines.append(
                {
                    "task_id": t["id"],
                    "project_id": t["project_id"],
                    "project_name": t["project_name"],
                    "title": t["title"],
                    "planned_end": t["planned_end"],
                    "progress_percent": t["progress_percent"],
                    "is_overdue": pend < today,
                }
            )

    cursor.execute(
        f"""
        SELECT t.id as task_id, t.title, t.project_id, p.name as project_name,
               a.risk_level, a.risk_score, a.predicted_delay_days
        FROM tasks t
        JOIN projects p ON t.project_id = p.id
        JOIN ai_risk_assessments a ON a.id = (
            SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1
        )
        WHERE t.project_id IN ({placeholders}) AND a.risk_level = 'High'
        ORDER BY a.risk_score DESC
        """,
        proj_ids,
    )
    critical_risk_items = [dict(r) for r in cursor.fetchall()]

    conn.close()
    return {
        "total_projects": len(projects),
        "active_projects": active_projects,
        "completed_projects": completed_projects,
        "delayed_projects": delayed_projects,
        "total_budget": total_budget,
        "actual_expenditure": actual_expenditure,
        "remaining_budget": remaining_budget,
        "overall_progress": overall_progress,
        "pending_tasks": pending_tasks,
        "critical_risks": len(critical_risk_items),
        "upcoming_deadlines": upcoming_deadlines[:8],
        "critical_risk_items": critical_risk_items[:8],
    }


@router.get("")
def list_projects(
    include_archived: bool = Query(False),
    current_user: dict = Depends(get_current_user),
):
    conn = get_db()
    cursor = conn.cursor()

    archive_clause = "" if include_archived else "AND p.is_archived = 0"
    if current_user["role"] == "super_admin":
        cursor.execute(f"SELECT p.* FROM projects p WHERE 1=1 {archive_clause} ORDER BY p.id ASC")
    else:
        cursor.execute(
            f"""
            SELECT DISTINCT p.* FROM projects p
            LEFT JOIN project_members pm ON p.id = pm.project_id
            WHERE (p.owner_id = ? OR pm.user_id = ?) {archive_clause}
            ORDER BY p.id ASC
            """,
            (current_user["id"], current_user["id"]),
        )
    projects = [dict(p) for p in cursor.fetchall()]

    for p in projects:
        pid = p["id"]
        cursor.execute("SELECT COUNT(*) as count, AVG(progress_percent) as avg_progress FROM tasks WHERE project_id = ?", (pid,))
        t_stat = cursor.fetchone()
        p["total_tasks"] = t_stat["count"] or 0
        p["avg_progress"] = round(t_stat["avg_progress"] or 0.0, 1)

        cursor.execute(
            """
            SELECT COUNT(DISTINCT t.id) as count FROM tasks t
            JOIN ai_risk_assessments a ON a.id = (
                SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1
            )
            WHERE t.project_id = ? AND a.risk_level = 'High'
            """,
            (pid,),
        )
        p["high_risk_tasks_count"] = cursor.fetchone()["count"] or 0

        cursor.execute("SELECT COALESCE(SUM(planned_amount), 0) as planned, COALESCE(SUM(actual_amount), 0) as actual FROM expenses WHERE project_id = ?", (pid,))
        e_stat = cursor.fetchone()
        p["planned_spent"] = round(e_stat["planned"] or 0.0, 2)
        p["actual_spent"] = round(e_stat["actual"] or 0.0, 2)

    conn.close()
    return projects


@router.get("/{project_id}")
def get_project(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    project = verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM phases WHERE project_id = ? ORDER BY order_index ASC", (project_id,))
    project["phases"] = [dict(ph) for ph in cursor.fetchall()]
    cursor.execute(
        """
        SELECT pm.id, pm.user_id, pm.project_role, u.username, u.full_name, u.email
        FROM project_members pm
        JOIN users u ON pm.user_id = u.id
        WHERE pm.project_id = ?
        """,
        (project_id,),
    )
    project["members"] = [dict(m) for m in cursor.fetchall()]
    conn.close()
    return project


@router.post("")
def create_project(
    data: ProjectCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    p_start = _parse_date(data.planned_start_date)
    p_end = _parse_date(data.planned_end_date)
    if not p_start or not p_end:
        raise HTTPException(status_code=400, detail="Valid planned start and end dates (YYYY-MM-DD) are required.")
    if p_end < p_start:
        raise HTTPException(status_code=400, detail="Planned end date cannot be earlier than start date.")

    allowed_statuses = {"Planning", "In Progress", "Delayed", "On Hold", "Completed"}
    status_val = data.status if data.status in allowed_statuses else "Planning"

    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO projects (
                owner_id, name, code, description, location, client_name, client_email,
                project_manager, planned_start_date, planned_end_date, budget, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"],
                data.name.strip(),
                data.code.strip().upper(),
                data.description,
                data.location.strip(),
                data.client_name or "",
                data.client_email or "",
                data.project_manager or current_user["full_name"],
                data.planned_start_date,
                data.planned_end_date,
                data.budget,
                status_val,
            ),
        )
        pid = cursor.lastrowid

        default_phases = [
            "Phase 1: Site Preparation & Substructure",
            "Phase 2: Superstructure & Framing",
            "Phase 3: MEP & Building Services",
            "Phase 4: Finishing & Handover",
        ]
        for idx, ph_name in enumerate(default_phases, start=1):
            cursor.execute("INSERT INTO phases (project_id, name, order_index) VALUES (?, ?, ?)", (pid, ph_name, idx))

        conn.commit()
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=400, detail=f"Could not create project: {e}")

    cursor.execute("SELECT * FROM projects WHERE id = ?", (pid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.put("/{project_id}")
def update_project(
    project_id: int,
    data: ProjectUpdate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)
    cursor = conn.cursor()

    updates = []
    params = []
    for k, v in data.model_dump(exclude_unset=True).items():
        updates.append(f"{k} = ?")
        params.append(v)

    if updates:
        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(project_id)
        cursor.execute(f"UPDATE projects SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()

    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated


@router.post("/{project_id}/archive")
def toggle_archive_project(
    project_id: int,
    archive: bool = True,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)
    cursor = conn.cursor()
    cursor.execute("UPDATE projects SET is_archived = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (1 if archive else 0, project_id))
    conn.commit()
    conn.close()
    return {"success": True, "project_id": project_id, "is_archived": archive}


@router.delete("/{project_id}")
def delete_project(
    project_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_project_id": project_id}


@router.post("/{project_id}/members")
def add_project_member(
    project_id: int,
    data: ProjectMemberAdd,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE id = ?", (data.user_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="User not found.")
    try:
        cursor.execute(
            """
            INSERT INTO project_members (project_id, user_id, project_role)
            VALUES (?, ?, ?)
            ON CONFLICT(project_id, user_id) DO UPDATE SET project_role = excluded.project_role
            """,
            (project_id, data.user_id, data.project_role),
        )
        conn.commit()
    except Exception as e:
        conn.close()
        raise HTTPException(status_code=400, detail=str(e))
    conn.close()
    return {"success": True, "project_id": project_id, "user_id": data.user_id}


@router.get("/{project_id}/kpi")
def get_project_kpi(project_id: int, current_user: dict = Depends(get_current_user)):
    """
    Computes authentic Construction Earned Value Management (EVM) metrics from real records:
    - PV (Planned Value): prorated planned task costs up to today
    - EV (Earned Value): sum(task.planned_cost * progress_percent / 100)
    - AC (Actual Cost): sum(expenses.actual_amount)
    - CV (Cost Variance) = EV - AC, SV (Schedule Variance) = EV - PV
    - SPI = EV / PV, CPI = EV / AC, EAC = Budget / CPI
    """
    conn = get_db()
    proj = verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()

    cursor.execute("SELECT planned_start, planned_end, planned_cost, actual_cost, progress_percent, status FROM tasks WHERE project_id = ?", (project_id,))
    tasks = cursor.fetchall()

    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if float(t["progress_percent"] or 0.0) >= 100.0)
    in_progress_tasks = sum(1 for t in tasks if 0.0 < float(t["progress_percent"] or 0.0) < 100.0)
    not_started_tasks = sum(1 for t in tasks if float(t["progress_percent"] or 0.0) == 0.0)

    budget = float(proj["budget"] or 0.0)
    cursor.execute("SELECT COALESCE(SUM(actual_amount), 0) as actual_spent, COALESCE(SUM(planned_amount), 0) as planned_spent FROM expenses WHERE project_id = ?", (project_id,))
    exp = cursor.fetchone()
    ac = float(exp["actual_spent"] or 0.0)
    if ac == 0.0 and total_tasks > 0:
        ac = sum(float(t["actual_cost"] or 0.0) for t in tasks)

    today = date.today()
    pv = 0.0
    ev = 0.0
    total_task_planned_cost = sum(float(t["planned_cost"] or 0.0) for t in tasks)

    for t in tasks:
        t_cost = float(t["planned_cost"] or 0.0)
        prog = float(t["progress_percent"] or 0.0)
        ev += t_cost * (prog / 100.0)

        ps = _parse_date(t["planned_start"])
        pe = _parse_date(t["planned_end"])
        if ps and pe and t_cost > 0:
            dur = max(1, (pe - ps).days)
            elapsed = max(0, min(dur, (today - ps).days))
            pv += t_cost * (elapsed / dur)

    # Fallback if tasks exist without per-task cost, prorate against project budget
    if total_task_planned_cost == 0.0 and total_tasks > 0 and budget > 0:
        avg_prog = sum(float(t["progress_percent"] or 0.0) for t in tasks) / total_tasks
        ev = budget * (avg_prog / 100.0)
        ps_p = _parse_date(proj["planned_start_date"])
        pe_p = _parse_date(proj["planned_end_date"])
        if ps_p and pe_p:
            dur_p = max(1, (pe_p - ps_p).days)
            el_p = max(0, min(dur_p, (today - ps_p).days))
            pv = budget * (el_p / dur_p)

    spi = round(ev / pv, 2) if pv > 0 else (1.0 if ev == 0 else 1.0)
    cpi = round(ev / ac, 2) if ac > 0 else 1.0
    cv = round(ev - ac, 2)
    sv = round(ev - pv, 2)
    eac = round(budget / cpi, 2) if (cpi > 0 and budget > 0) else round(budget, 2)
    remaining_budget = round(budget - ac, 2)
    avg_progress = round(sum(float(t["progress_percent"] or 0.0) for t in tasks) / total_tasks, 1) if total_tasks > 0 else 0.0

    cursor.execute(
        """
        SELECT a.risk_level, COUNT(DISTINCT a.task_id) as count
        FROM ai_risk_assessments a
        JOIN tasks t ON a.task_id = t.id
        WHERE a.id = (SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1)
        AND t.project_id = ?
        GROUP BY a.risk_level
        """,
        (project_id,),
    )
    risk_counts = {r["risk_level"]: r["count"] for r in cursor.fetchall()}
    high_risk_count = risk_counts.get("High", 0)
    medium_risk_count = risk_counts.get("Medium", 0)
    low_risk_count = risk_counts.get("Low", 0)

    if total_tasks == 0:
        health = "Awaiting Schedule"
        health_color = "slate"
    elif spi >= 0.95 and cpi >= 0.95 and high_risk_count == 0:
        health = "Good / On Track"
        health_color = "emerald"
    elif spi >= 0.85 and cpi >= 0.85 and high_risk_count <= 1:
        health = "Caution / Minor Variance"
        health_color = "amber"
    else:
        health = "Critical / Action Required"
        health_color = "rose"

    conn.close()
    return {
        "project_id": project_id,
        "name": proj["name"],
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "not_started_tasks": not_started_tasks,
        "avg_progress": avg_progress,
        "budget": budget,
        "remaining_budget": remaining_budget,
        "planned_value_pv": round(pv, 2),
        "earned_value_ev": round(ev, 2),
        "actual_cost_ac": round(ac, 2),
        "cost_variance_cv": cv,
        "schedule_variance_sv": sv,
        "estimate_at_completion_eac": eac,
        "schedule_performance_index_spi": spi,
        "cost_performance_index_cpi": cpi,
        "overall_health": health,
        "health_color": health_color,
        "high_risk_tasks": high_risk_count,
        "medium_risk_tasks": medium_risk_count,
        "low_risk_tasks": low_risk_count,
    }


@router.get("/{project_id}/s-curve")
def get_s_curve_data(project_id: int, current_user: dict = Depends(get_current_user)):
    """
    Computes Planned vs Actual S-Curve from real task schedules and real progress_logs.
    Returns empty actual series if no progress logs have been recorded yet.
    """
    conn = get_db()
    proj = verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()

    p_start = _parse_date(proj["planned_start_date"]) or date.today()
    p_end = _parse_date(proj["planned_end_date"]) or (p_start + timedelta(days=30))
    total_days = max(1, (p_end - p_start).days)

    cursor.execute("SELECT id, planned_start, planned_end, planned_cost FROM tasks WHERE project_id = ?", (project_id,))
    tasks = [dict(t) for t in cursor.fetchall()]

    cursor.execute(
        """
        SELECT pl.task_id, pl.log_date, pl.reported_progress
        FROM progress_logs pl
        JOIN tasks t ON pl.task_id = t.id
        WHERE t.project_id = ?
        ORDER BY pl.log_date ASC, pl.id ASC
        """,
        (project_id,),
    )
    logs = [dict(l) for l in cursor.fetchall()]
    conn.close()

    today = date.today()
    total_cost = sum(float(t["planned_cost"] or 0.0) for t in tasks)
    use_equal_weights = total_cost == 0.0

    timeline_points = []
    for step in range(11):
        frac = step / 10.0
        pt_date = p_start + timedelta(days=int(total_days * frac))

        # Real planned progress at pt_date from tasks
        if tasks:
            planned_acc = 0.0
            for t in tasks:
                ts = _parse_date(t["planned_start"]) or p_start
                te = _parse_date(t["planned_end"]) or p_end
                weight = (1.0 / len(tasks)) if use_equal_weights else (float(t["planned_cost"] or 0.0) / total_cost)
                if pt_date >= te:
                    t_frac = 1.0
                elif pt_date <= ts:
                    t_frac = 0.0
                else:
                    t_frac = (pt_date - ts).days / max(1, (te - ts).days)
                planned_acc += weight * t_frac * 100.0
            planned_val = round(planned_acc, 1)
        else:
            planned_val = round(frac * 100.0, 1)

        # Real actual progress at pt_date from progress_logs
        actual_val = None
        if logs and pt_date <= today and tasks:
            latest_by_task = {}
            for l in logs:
                ld = _parse_date(l["log_date"])
                if ld and ld <= pt_date:
                    latest_by_task[l["task_id"]] = float(l["reported_progress"] or 0.0)
            if latest_by_task:
                actual_acc = 0.0
                for t in tasks:
                    weight = (1.0 / len(tasks)) if use_equal_weights else (float(t["planned_cost"] or 0.0) / total_cost)
                    actual_acc += weight * latest_by_task.get(t["id"], 0.0)
                actual_val = round(actual_acc, 1)

        timeline_points.append(
            {
                "step": step,
                "date": str(pt_date),
                "label": f"Day {int(total_days * frac)}",
                "planned_percent": planned_val,
                "actual_percent": actual_val,
            }
        )

    return timeline_points
