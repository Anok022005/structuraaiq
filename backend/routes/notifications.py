from fastapi import APIRouter, Depends
from backend.database import get_db
from backend.auth_utils import get_current_user

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def get_notifications(current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 30",
        (current_user["id"],),
    )
    notifications = [dict(n) for n in cursor.fetchall()]

    cursor.execute(
        "SELECT COUNT(*) as unread FROM notifications WHERE user_id = ? AND is_read = 0",
        (current_user["id"],),
    )
    unread_count = cursor.fetchone()["unread"] or 0
    conn.close()

    return {
        "unread_count": unread_count,
        "notifications": notifications,
    }


@router.post("/mark-all-read")
def mark_all_read(current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", (current_user["id"],))
    conn.commit()
    conn.close()
    return {"success": True}


@router.post("/{notification_id}/read")
def mark_single_read(notification_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
        (notification_id, current_user["id"]),
    )
    conn.commit()
    conn.close()
    return {"success": True}
