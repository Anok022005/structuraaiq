from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from backend.database import get_db
from backend.schemas import ExpenseCreate, ExpenseUpdate
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/expenses", tags=["Expenses"])


@router.get("")
def list_expenses(project_id: Optional[int] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        cursor.execute(
            """
            SELECT e.*, t.title as task_title
            FROM expenses e
            LEFT JOIN tasks t ON e.task_id = t.id
            WHERE e.project_id = ?
            ORDER BY e.id DESC
            """,
            (project_id,),
        )
    else:
        if current_user["role"] == "super_admin":
            cursor.execute("SELECT e.*, t.title as task_title FROM expenses e LEFT JOIN tasks t ON e.task_id = t.id ORDER BY e.id DESC")
        else:
            cursor.execute(
                """
                SELECT DISTINCT e.*, t.title as task_title
                FROM expenses e
                LEFT JOIN tasks t ON e.task_id = t.id
                JOIN projects p ON e.project_id = p.id
                LEFT JOIN project_members pm ON p.id = pm.project_id
                WHERE p.owner_id = ? OR pm.user_id = ?
                ORDER BY e.id DESC
                """,
                (current_user["id"], current_user["id"]),
            )
    expenses = [dict(e) for e in cursor.fetchall()]
    conn.close()
    return expenses


@router.get("/summary")
def get_expense_summary(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT category, SUM(planned_amount) as total_planned, SUM(actual_amount) as total_actual
        FROM expenses
        WHERE project_id = ?
        GROUP BY category
        """,
        (project_id,),
    )
    rows = cursor.fetchall()
    conn.close()

    breakdown = []
    total_planned = 0.0
    total_actual = 0.0

    for r in rows:
        p = round(r["total_planned"] or 0.0, 2)
        a = round(r["total_actual"] or 0.0, 2)
        total_planned += p
        total_actual += a
        breakdown.append(
            {
                "category": r["category"],
                "planned": p,
                "actual": a,
                "variance": round(a - p, 2),
            }
        )

    return {
        "project_id": project_id,
        "total_planned": round(total_planned, 2),
        "total_actual": round(total_actual, 2),
        "total_variance": round(total_actual - total_planned, 2),
        "categories": breakdown,
    }


@router.post("")
def create_expense(
    data: ExpenseCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "finance_manager"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, data.project_id, write=True)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO expenses (
            project_id, task_id, category, description, vendor_name, payment_status,
            planned_amount, actual_amount, date_incurred, invoice_ref
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            data.project_id,
            data.task_id,
            data.category,
            data.description.strip(),
            data.vendor_name or "",
            data.payment_status,
            data.planned_amount,
            data.actual_amount,
            data.date_incurred,
            data.invoice_ref,
        ),
    )
    eid = cursor.lastrowid
    conn.commit()

    cursor.execute("SELECT * FROM expenses WHERE id = ?", (eid,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.put("/{expense_id}")
def update_expense(
    expense_id: int,
    data: ExpenseUpdate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "finance_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM expenses WHERE id = ?", (expense_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Expense record not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)

    updates = []
    params = []
    for k, v in data.model_dump(exclude_unset=True).items():
        updates.append(f"{k} = ?")
        params.append(v)

    if updates:
        params.append(expense_id)
        cursor.execute(f"UPDATE expenses SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()

    cursor.execute("SELECT * FROM expenses WHERE id = ?", (expense_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated


@router.delete("/{expense_id}")
def delete_expense(
    expense_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "finance_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM expenses WHERE id = ?", (expense_id,))
    existing = cursor.fetchone()
    if not existing:
        conn.close()
        raise HTTPException(status_code=404, detail="Expense record not found")
    verify_project_access(conn, current_user, existing["project_id"], write=True)

    cursor.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_expense_id": expense_id}
