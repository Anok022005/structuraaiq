import io
import csv
import json
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Response, Depends
from fastapi.responses import StreamingResponse
from backend.database import get_db
from backend.auth_utils import get_current_user, verify_project_access

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

router = APIRouter(prefix="/api/reports", tags=["Reports & Exports"])


@router.get("/summary/{project_id}")
def get_executive_summary_report(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    project = verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT t.id, t.title, t.planned_start, t.planned_end, t.progress_percent, t.status, t.priority,
               t.is_critical_path, t.planned_cost, t.actual_cost,
               a.risk_level, a.risk_score, a.predicted_delay_days, a.key_factors, a.recommended_actions
        FROM tasks t
        LEFT JOIN ai_risk_assessments a ON a.id = (
            SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1
        )
        WHERE t.project_id = ?
        ORDER BY COALESCE(a.risk_score, 0) DESC
        """,
        (project_id,),
    )
    tasks = []
    for r in cursor.fetchall():
        row = dict(r)
        for jf in ("key_factors", "recommended_actions"):
            try:
                row[jf] = json.loads(row[jf]) if row[jf] else []
            except Exception:
                row[jf] = []
        tasks.append(row)

    cursor.execute("SELECT * FROM materials WHERE project_id = ?", (project_id,))
    materials = [dict(m) for m in cursor.fetchall()]

    cursor.execute(
        "SELECT category, SUM(planned_amount) as planned, SUM(actual_amount) as actual FROM expenses WHERE project_id = ? GROUP BY category",
        (project_id,),
    )
    expenses = [dict(e) for e in cursor.fetchall()]

    cursor.execute(
        "SELECT COUNT(*) as total_punches, AVG(confidence_score) as avg_conf FROM worker_attendance WHERE project_id = ?",
        (project_id,),
    )
    att_row = dict(cursor.fetchone())

    cursor.execute("SELECT status, COUNT(*) as cnt FROM site_issues WHERE project_id = ? GROUP BY status", (project_id,))
    issues_summary = {r["status"]: r["cnt"] for r in cursor.fetchall()}

    conn.close()
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "project": project,
        "tasks": tasks,
        "materials": materials,
        "expenses": expenses,
        "attendance_summary": att_row,
        "issues_summary": issues_summary,
    }


@router.get("/csv/tasks")
def export_tasks_csv(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT t.id, t.title, t.planned_start, t.planned_end, t.progress_percent, t.status, t.priority,
               t.planned_cost, t.actual_cost, t.is_critical_path,
               a.risk_level, a.risk_score, a.predicted_delay_days
        FROM tasks t
        LEFT JOIN ai_risk_assessments a ON a.id = (
            SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1
        )
        WHERE t.project_id = ?
        ORDER BY t.id ASC
        """,
        (project_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    output.write("\ufeff")  # UTF-8 BOM for Excel compatibility
    writer = csv.writer(output)
    writer.writerow(
        [
            "Task ID", "Title", "Planned Start", "Planned End", "Progress (%)", "Status",
            "Priority", "Planned Cost", "Actual Cost", "Critical Path", "AI Risk Level",
            "Risk Score (0-100)", "Predicted Delay (Days)",
        ]
    )

    for r in rows:
        writer.writerow(
            [
                r["id"], r["title"], r["planned_start"], r["planned_end"], r["progress_percent"],
                r["status"], r["priority"], r["planned_cost"], r["actual_cost"],
                "Yes" if r["is_critical_path"] else "No",
                r["risk_level"] or "N/A", r["risk_score"] or 0, r["predicted_delay_days"] or 0,
            ]
        )

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=structura_project_{project_id}_tasks.csv"},
    )


@router.get("/csv/expenses")
def export_expenses_csv(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, category, description, vendor_name, payment_status, planned_amount, actual_amount, date_incurred, invoice_ref FROM expenses WHERE project_id = ? ORDER BY id ASC",
        (project_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(["ID", "Category", "Description", "Vendor", "Status", "Planned Amount", "Actual Amount", "Variance", "Date", "Invoice Ref"])
    for r in rows:
        var = round(float(r["actual_amount"] or 0) - float(r["planned_amount"] or 0), 2)
        writer.writerow([r["id"], r["category"], r["description"], r["vendor_name"], r["payment_status"], r["planned_amount"], r["actual_amount"], var, r["date_incurred"], r["invoice_ref"]])

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=structura_project_{project_id}_financials.csv"},
    )


@router.get("/pdf/{project_id}")
def generate_pdf_report(project_id: int, current_user: dict = Depends(get_current_user)):
    if not HAS_REPORTLAB:
        raise HTTPException(status_code=500, detail="ReportLab library not available")

    conn = get_db()
    proj = verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT t.title, t.progress_percent, t.status, a.risk_level, a.risk_score, a.predicted_delay_days
        FROM tasks t
        LEFT JOIN ai_risk_assessments a ON a.id = (
            SELECT id FROM ai_risk_assessments WHERE task_id = t.id ORDER BY id DESC LIMIT 1
        )
        WHERE t.project_id = ?
        ORDER BY COALESCE(a.risk_score, 0) DESC LIMIT 15
        """,
        (project_id,),
    )
    task_rows = cursor.fetchall()

    cursor.execute("SELECT COALESCE(SUM(planned_amount), 0) as p, COALESCE(SUM(actual_amount), 0) as a FROM expenses WHERE project_id = ?", (project_id,))
    exp_tot = cursor.fetchone()
    conn.close()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()

    elements = []
    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    elements.append(Paragraph("STRUCTURAA — Project Audit & Performance Report", title_style))
    elements.append(Paragraph(f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]))
    elements.append(Spacer(1, 12))

    p_data = [
        [Paragraph("<b>Project:</b>", styles["Normal"]), Paragraph(proj["name"], styles["Normal"]),
         Paragraph("<b>Code:</b>", styles["Normal"]), Paragraph(proj["code"], styles["Normal"])],
        [Paragraph("<b>Location:</b>", styles["Normal"]), Paragraph(proj["location"], styles["Normal"]),
         Paragraph("<b>Budget:</b>", styles["Normal"]), Paragraph(f"${proj['budget']:,.2f}", styles["Normal"])],
        [Paragraph("<b>Client:</b>", styles["Normal"]), Paragraph(proj.get("client_name") or "—", styles["Normal"]),
         Paragraph("<b>Actual Spend:</b>", styles["Normal"]), Paragraph(f"${float(exp_tot['a'] or 0):,.2f}", styles["Normal"])],
        [Paragraph("<b>Planned Start:</b>", styles["Normal"]), Paragraph(str(proj["planned_start_date"]), styles["Normal"]),
         Paragraph("<b>Planned Finish:</b>", styles["Normal"]), Paragraph(str(proj["planned_end_date"]), styles["Normal"])],
    ]
    p_table = Table(p_data, colWidths=[95, 185, 85, 175])
    p_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e2e8f0")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(p_table)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("<b>Schedule & Risk Assessment Summary:</b>", styles["Heading2"]))
    elements.append(Spacer(1, 8))

    if task_rows:
        t_data = [["Task Title", "Progress", "Status", "Risk Level", "Score", "Delay Est."]]
        for t in task_rows:
            t_data.append(
                [
                    t["title"][:32],
                    f"{t['progress_percent']}%",
                    t["status"],
                    t["risk_level"] or "Low",
                    f"{t['risk_score'] or 0:.0f}/100",
                    f"+{t['predicted_delay_days'] or 0:.1f}d",
                ]
            )
        t_table = Table(t_data, colWidths=[180, 60, 80, 80, 60, 80])
        t_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("ALIGN", (1, 1), (-1, -1), "CENTER"),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(t_table)
    else:
        elements.append(Paragraph("No tasks scheduled in this project yet.", styles["Normal"]))

    elements.append(Spacer(1, 20))
    elements.append(Paragraph("<i>Report generated from live project database records by Structura.</i>", styles["Normal"]))

    doc.build(elements)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=structura_project_{project_id}_audit.pdf"},
    )
