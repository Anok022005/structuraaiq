import os
import io
import uuid
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.database import init_db
from backend.ml.risk_engine import risk_engine
from backend.ml.what_if_simulator import WhatIfSimulator

init_db()
client = TestClient(app)


def _register_user(role="project_owner"):
    uid = uuid.uuid4().hex[:8]
    payload = {
        "full_name": f"Test User {uid}",
        "username": f"user_{uid}",
        "email": f"user_{uid}@example.com",
        "password": "StrongPassword123!",
        "role": role,
    }
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()
    return data["user"], data["token"], payload


def test_healthcheck():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_protected_routes_require_auth():
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/expenses").status_code == 401
    assert client.get("/api/team/attendance").status_code == 401


def test_new_account_starts_with_clean_empty_workspace():
    user, token, creds = _register_user("project_owner")
    headers = {"Authorization": f"Bearer {token}"}

    # Zero projects
    res = client.get("/api/projects", headers=headers)
    assert res.status_code == 200
    assert res.json() == []

    # Zero portfolio dashboard metrics
    dash = client.get("/api/projects/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    d = dash.json()
    assert d["total_projects"] == 0
    assert d["total_budget"] == 0.0
    assert d["actual_expenditure"] == 0.0

    # Zero workers & attendance
    team = client.get("/api/team", headers=headers).json()
    assert team["workers"] == []
    att = client.get("/api/team/attendance", headers=headers).json()
    assert att["records"] == []
    assert att["summary"]["total_workers"] == 0


def test_login_and_password_verification():
    user, token, creds = _register_user("project_manager")
    res = client.post("/api/auth/login", json={"username": creds["username"], "password": creds["password"]})
    assert res.status_code == 200
    assert res.json()["token"]

    bad = client.post("/api/auth/login", json={"username": creds["username"], "password": "wrong-password"})
    assert bad.status_code == 401


def test_workspace_isolation_and_rbac():
    _, token_a, _ = _register_user("project_owner")
    _, token_b, _ = _register_user("project_owner")
    _, token_viewer, _ = _register_user("client_viewer")

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}
    headers_v = {"Authorization": f"Bearer {token_viewer}"}

    # Viewer cannot create a project
    res_v = client.post(
        "/api/projects",
        headers=headers_v,
        json={
            "name": "Unauthorized Project",
            "code": f"PRJ-{uuid.uuid4().hex[:6]}",
            "location": "Site X",
            "planned_start_date": "2026-01-01",
            "planned_end_date": "2026-06-01",
            "budget": 100000,
        },
    )
    assert res_v.status_code == 403

    # User A creates a project
    p_res = client.post(
        "/api/projects",
        headers=headers_a,
        json={
            "name": "Bridge Expansion",
            "code": f"BRG-{uuid.uuid4().hex[:6]}",
            "location": "North Sector",
            "planned_start_date": "2026-01-01",
            "planned_end_date": "2026-06-01",
            "budget": 500000,
        },
    )
    assert p_res.status_code == 200
    pid = p_res.json()["id"]

    # User B cannot access User A's project
    assert client.get(f"/api/projects/{pid}", headers=headers_b).status_code == 403
    assert client.delete(f"/api/projects/{pid}", headers=headers_b).status_code == 403


def test_full_project_task_cpm_evm_upload_and_reports_flow():
    _, token, _ = _register_user("project_owner")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create Project
    p_res = client.post(
        "/api/projects",
        headers=headers,
        json={
            "name": "Commercial Complex A",
            "code": f"CMP-{uuid.uuid4().hex[:6]}",
            "location": "Downtown",
            "client_name": "Metro Corp",
            "planned_start_date": "2026-01-01",
            "planned_end_date": "2026-04-01",
            "budget": 200000.0,
        },
    )
    assert p_res.status_code == 200
    pid = p_res.json()["id"]

    # 2. Create Dependent Tasks
    t1 = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "project_id": pid,
            "title": "Foundation Excavation",
            "planned_start": "2026-01-01",
            "planned_end": "2026-01-11",
            "planned_cost": 50000.0,
            "is_critical_path": 1,
        },
    ).json()

    t2 = client.post(
        "/api/tasks",
        headers=headers,
        json={
            "project_id": pid,
            "title": "Column Casting",
            "planned_start": "2026-01-12",
            "planned_end": "2026-01-22",
            "planned_cost": 100000.0,
            "is_critical_path": 1,
            "dependency_ids": [t1["id"]],
        },
    ).json()

    # 3. CPM Calculation
    cpm = client.get(f"/api/tasks/cpm/{pid}", headers=headers).json()
    assert cpm["project_duration_days"] == 20
    assert all(n["is_critical"] for n in cpm["tasks"])

    # 4. Log Progress
    prog = client.post(
        f"/api/tasks/{t1['id']}/progress",
        headers=headers,
        json={"log_date": "2026-01-10", "reported_progress": 100.0, "daily_notes": "Completed on time"},
    )
    assert prog.status_code == 200
    assert prog.json()["new_status"] == "Completed"

    # 5. Expense & Real EVM
    exp = client.post(
        "/api/expenses",
        headers=headers,
        json={
            "project_id": pid,
            "category": "Materials",
            "description": "Concrete & Steel",
            "vendor_name": "BuildSupply",
            "payment_status": "Paid",
            "planned_amount": 50000.0,
            "actual_amount": 40000.0,
            "date_incurred": "2026-01-08",
        },
    )
    assert exp.status_code == 200

    kpi = client.get(f"/api/projects/{pid}/kpi", headers=headers).json()
    assert kpi["earned_value_ev"] == 50000.0
    assert kpi["actual_cost_ac"] == 40000.0
    assert kpi["cost_performance_index_cpi"] == 1.25
    assert kpi["remaining_budget"] == 160000.0

    # 6. Document Upload & Download
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"project_id": str(pid), "title": "Site Blueprint", "file_category": "Blueprint"},
        files={"file": ("plan.txt", io.BytesIO(b"Blueprint spec"), "text/plain")},
    )
    assert up.status_code == 200
    doc = up.json()
    dl = client.get(f"/api/documents/download/{doc['stored_filename']}", headers=headers)
    assert dl.status_code == 200
    assert dl.content == b"Blueprint spec"

    # 7. Reports (CSV & PDF)
    csv_res = client.get(f"/api/reports/csv/tasks?project_id={pid}", headers=headers)
    assert csv_res.status_code == 200
    assert "Foundation Excavation" in csv_res.text

    pdf_res = client.get(f"/api/reports/pdf/{pid}", headers=headers)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"

    # 8. Delete Project cleanup
    assert client.delete(f"/api/projects/{pid}", headers=headers).status_code == 200


def test_ai_risk_and_what_if_engines():
    assessment = risk_engine.assess_risk(
        {
            "title": "Column Casting",
            "planned_duration_days": 10,
            "progress_percent": 25.0,
            "planned_start": "2026-09-20",
            "material_delay_days": 3,
            "required_workers": 10,
            "allocated_workers": 6,
            "is_critical_path": 1,
            "planned_cost": 220000.0,
            "actual_cost": 180000.0,
        }
    )
    assert assessment["risk_level"] in ["Medium", "High"]

    sim = WhatIfSimulator.simulate_delay(
        tasks=[
            {"id": 1, "title": "Foundation", "planned_end": "2026-10-01", "dependency_ids": []},
            {"id": 2, "title": "Columns", "planned_end": "2026-10-15", "dependency_ids": [1]},
            {"id": 3, "title": "Slab", "planned_end": "2026-10-30", "dependency_ids": [2]},
        ],
        target_task_id=2,
        added_delay_days=5,
        daily_overhead_rate=2000.0,
    )
    assert sim["overall_project_delay_days"] == 5
    assert sim["estimated_cost_impact"] == 10000.0


def test_ai_vision_image_compare_analytics_and_delete():
    import cv2
    import numpy as np

    _, token, _ = _register_user("project_owner")
    headers = {"Authorization": f"Bearer {token}"}

    p_res = client.post(
        "/api/projects",
        headers=headers,
        json={
            "name": "Vision Site A",
            "code": f"VIS-{uuid.uuid4().hex[:6]}",
            "location": "Sector 9",
            "planned_start_date": "2026-01-01",
            "planned_end_date": "2026-05-01",
            "budget": 100000.0,
        },
    )
    assert p_res.status_code == 200
    pid = p_res.json()["id"]

    # Create a real synthetic test image (640x480)
    img1 = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.rectangle(img1, (50, 50), (300, 400), (180, 140, 100), -1)
    _, buf1 = cv2.imencode(".jpg", img1)

    img2 = img1.copy()
    cv2.rectangle(img2, (320, 100), (580, 420), (50, 180, 220), -1)
    _, buf2 = cv2.imencode(".jpg", img2)

    # 1. Image Analysis
    res_img = client.post(
        "/api/vision/images/analyze",
        headers=headers,
        data={"project_id": str(pid), "analysis_type": "image_detection", "confidence_threshold": "0.35"},
        files={"file": ("site1.jpg", io.BytesIO(buf1.tobytes()), "image/jpeg")},
    )
    assert res_img.status_code == 200, res_img.text
    a1 = res_img.json()
    assert a1["status"] == "completed"
    assert a1["annotated_file_url"]
    assert a1["model_name"]

    # Serve annotated file
    ann_res = client.get(a1["annotated_file_url"], headers=headers)
    assert ann_res.status_code == 200

    # 2. Progress Compare
    res_cmp = client.post(
        "/api/vision/progress/compare",
        headers=headers,
        data={"project_id": str(pid), "confidence_threshold": "0.35"},
        files={
            "previous_image": ("prev.jpg", io.BytesIO(buf1.tobytes()), "image/jpeg"),
            "current_image": ("curr.jpg", io.BytesIO(buf2.tobytes()), "image/jpeg"),
        },
    )
    assert res_cmp.status_code == 200, res_cmp.text
    cmp_data = res_cmp.json()
    assert cmp_data["visual_change_percent"] > 0.0

    # 3. Verify & Analytics
    ver = client.post(f"/api/vision/analyses/{a1['id']}/verify", headers=headers)
    assert ver.status_code == 200
    assert ver.json()["verified_by"]

    analytics = client.get(f"/api/vision/projects/{pid}/analytics", headers=headers)
    assert analytics.status_code == 200
    assert analytics.json()["total_analyses"] >= 2

    # 4. Cleanup
    assert client.delete(f"/api/vision/analyses/{a1['id']}", headers=headers).status_code == 200
    assert client.delete(f"/api/vision/analyses/{cmp_data['id']}", headers=headers).status_code == 200
    assert client.delete(f"/api/projects/{pid}", headers=headers).status_code == 200
