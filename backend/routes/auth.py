import re
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, HTTPException, Depends
from backend.database import get_db, VALID_ROLES
from backend.config import OTP_EXPIRE_MINUTES, APP_ENV, logger
from backend.auth_utils import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
    require_roles,
)
from backend.schemas import (
    LoginRequest,
    RegisterRequest,
    SendOtpRequest,
    VerifyOtpRequest,
    RegisterWithOtpRequest,
    LoginWithOtpRequest,
    RoleUpdateRequest,
)
from backend.services.email_service import generate_otp, send_otp_email

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _is_valid_email(email: str) -> bool:
    pattern = r"^[\w\.\+\-]+@[\w\.-]+\.\w+$"
    return bool(re.match(pattern, email.strip()))


def _normalize_role(role: str) -> str:
    r = (role or "").strip().lower()
    if r in VALID_ROLES:
        return r
    return "project_manager"


@router.post("/register")
def register_account(data: RegisterRequest):
    email = data.email.strip().lower()
    username = data.username.strip().lower()
    full_name = data.full_name.strip()
    role = _normalize_role(data.role)

    if not _is_valid_email(email):
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")
    if not re.match(r"^[a-z0-9_\.]{3,50}$", username):
        raise HTTPException(status_code=400, detail="Username must be 3-50 characters (letters, numbers, underscores, dots).")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM users WHERE LOWER(username) = ?", (username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"Username '{username}' is already taken.")

    cursor.execute("SELECT id FROM users WHERE LOWER(email) = ?", (email,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"Email '{email}' is already registered.")

    # First registered user becomes super_admin if they chose admin/owner, otherwise honor chosen role
    cursor.execute("SELECT COUNT(*) as cnt FROM users")
    user_count = cursor.fetchone()["cnt"]
    if user_count == 0 and role not in ("super_admin", "project_owner"):
        role = "project_owner"

    pw_hash = hash_password(data.password)
    cursor.execute(
        """
        INSERT INTO users (username, password_hash, full_name, role, email, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
        """,
        (username, pw_hash, full_name, role, email),
    )
    uid = cursor.lastrowid
    conn.commit()

    cursor.execute("SELECT id, username, full_name, role, email, is_active, created_at FROM users WHERE id = ?", (uid,))
    user = dict(cursor.fetchone())
    conn.close()

    token = create_access_token(user)
    logger.info(f"New account registered: {username} ({role})")
    return {
        "success": True,
        "user": user,
        "token": token,
        "message": f"Welcome to Structura, {full_name}! Your clean workspace is ready.",
    }


@router.post("/send-otp")
def send_otp(req: SendOtpRequest):
    email = req.email.strip().lower()
    purpose = req.purpose.strip().lower()
    if not _is_valid_email(email):
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")

    if purpose not in ("signup", "login", "reset_password"):
        raise HTTPException(status_code=400, detail="Invalid OTP purpose.")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("SELECT id, username, full_name FROM users WHERE LOWER(email) = ?", (email,))
    existing_user = cursor.fetchone()

    if purpose == "signup" and existing_user:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"An account with email '{email}' already exists. Please sign in instead.",
        )

    if purpose == "login" and not existing_user:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail=f"No account found with email '{email}'. Please sign up first.",
        )

    cursor.execute(
        "UPDATE otp_verifications SET is_verified = -1 WHERE LOWER(email) = ? AND purpose = ? AND is_verified = 0",
        (email, purpose),
    )

    otp_code = generate_otp()
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=OTP_EXPIRE_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute(
        """
        INSERT INTO otp_verifications (email, otp_code, purpose, expires_at, attempts, is_verified)
        VALUES (?, ?, ?, ?, 0, 0)
        """,
        (email, otp_code, purpose, expires_at),
    )
    conn.commit()
    conn.close()

    dispatch_result = send_otp_email(email, otp_code, purpose)
    if not dispatch_result.get("success", True):
        raise HTTPException(status_code=502, detail=dispatch_result.get("message", "Failed to send OTP email."))

    response = {
        "success": True,
        "email": email,
        "purpose": purpose,
        "expires_in_minutes": OTP_EXPIRE_MINUTES,
        "message": dispatch_result.get("message", f"Verification code sent to {email}"),
        "delivered_via": dispatch_result.get("delivered_via", "smtp"),
    }
    if APP_ENV != "production" and dispatch_result.get("dev_otp"):
        logger.info(f"[DEV OTP] {email} ({purpose}): {dispatch_result['dev_otp']}")
    return response


@router.post("/verify-otp")
def verify_otp(req: VerifyOtpRequest):
    email = req.email.strip().lower()
    code = req.otp_code.strip()
    purpose = req.purpose.strip().lower()

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, otp_code, expires_at, attempts, is_verified
        FROM otp_verifications
        WHERE LOWER(email) = ? AND purpose = ? AND is_verified >= 0
        ORDER BY id DESC LIMIT 1
        """,
        (email, purpose),
    )
    row = cursor.fetchone()

    if not row:
        conn.close()
        raise HTTPException(status_code=400, detail="No active verification code found. Please request a new one.")

    record_id = row["id"]
    stored_code = row["otp_code"]
    expires_at_str = row["expires_at"]
    attempts = row["attempts"] or 0

    if attempts >= 3:
        conn.close()
        raise HTTPException(status_code=400, detail="Too many invalid attempts. Please request a new verification code.")

    try:
        exp_time = datetime.strptime(expires_at_str, "%Y-%m-%d %H:%M:%S")
        if datetime.now(timezone.utc).replace(tzinfo=None) > exp_time:
            conn.close()
            raise HTTPException(status_code=400, detail="Verification code has expired. Please request a new one.")
    except HTTPException:
        raise
    except Exception:
        pass

    if code != stored_code:
        cursor.execute("UPDATE otp_verifications SET attempts = attempts + 1 WHERE id = ?", (record_id,))
        conn.commit()
        conn.close()
        remaining = 2 - attempts
        raise HTTPException(
            status_code=400,
            detail=f"Invalid verification code. {max(0, remaining)} attempt(s) remaining.",
        )

    cursor.execute("UPDATE otp_verifications SET is_verified = 1 WHERE id = ?", (record_id,))
    conn.commit()
    conn.close()

    return {"success": True, "message": "Email verified successfully."}


@router.post("/register-with-otp")
def register_with_otp(data: RegisterWithOtpRequest):
    email = data.email.strip().lower()
    username = data.username.strip().lower()
    full_name = data.full_name.strip()
    role = _normalize_role(data.role)
    code = data.otp_code.strip()

    if not _is_valid_email(email):
        raise HTTPException(status_code=400, detail="Invalid email address.")

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, otp_code, expires_at, is_verified
        FROM otp_verifications
        WHERE LOWER(email) = ? AND purpose = 'signup' AND is_verified >= 0
        ORDER BY id DESC LIMIT 1
        """,
        (email,),
    )
    otp_record = cursor.fetchone()

    if not otp_record or otp_record["otp_code"] != code:
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid or expired verification code.")

    cursor.execute("SELECT id FROM users WHERE LOWER(username) = ?", (username,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"Username '{username}' is already taken.")

    cursor.execute("SELECT id FROM users WHERE LOWER(email) = ?", (email,))
    if cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=400, detail=f"Email '{email}' is already registered.")

    pw_hash = hash_password(data.password)
    cursor.execute(
        """
        INSERT INTO users (username, password_hash, full_name, role, email, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
        """,
        (username, pw_hash, full_name, role, email),
    )
    uid = cursor.lastrowid
    cursor.execute("UPDATE otp_verifications SET is_verified = 2 WHERE id = ?", (otp_record["id"],))
    conn.commit()

    cursor.execute("SELECT id, username, full_name, role, email, is_active, created_at FROM users WHERE id = ?", (uid,))
    user = dict(cursor.fetchone())
    conn.close()

    token = create_access_token(user)
    return {
        "success": True,
        "user": user,
        "token": token,
        "message": f"Welcome to Structura, {full_name}!",
    }


@router.post("/login-with-otp")
def login_with_otp(data: LoginWithOtpRequest):
    email = data.email.strip().lower()
    code = data.otp_code.strip()

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, otp_code, expires_at, is_verified
        FROM otp_verifications
        WHERE LOWER(email) = ? AND purpose = 'login' AND is_verified >= 0
        ORDER BY id DESC LIMIT 1
        """,
        (email,),
    )
    otp_record = cursor.fetchone()

    if not otp_record or otp_record["otp_code"] != code:
        conn.close()
        raise HTTPException(status_code=400, detail="Invalid or expired verification code.")

    cursor.execute("SELECT id, username, full_name, role, email, is_active FROM users WHERE LOWER(email) = ?", (email,))
    user = cursor.fetchone()
    if not user:
        conn.close()
        raise HTTPException(status_code=404, detail="No registered account found with this email.")

    user_dict = dict(user)
    if not user_dict.get("is_active", 1):
        conn.close()
        raise HTTPException(status_code=403, detail="User account is deactivated.")

    cursor.execute("UPDATE otp_verifications SET is_verified = 2 WHERE id = ?", (otp_record["id"],))
    conn.commit()
    conn.close()

    token = create_access_token(user_dict)
    return {
        "success": True,
        "user": user_dict,
        "token": token,
        "message": f"Welcome back, {user_dict['full_name']}!",
    }


@router.post("/login")
def login(creds: LoginRequest):
    identifier = creds.username.strip()
    password = creds.password

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, username, password_hash, full_name, role, email, is_active
        FROM users
        WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)
        """,
        (identifier, identifier),
    )
    user = cursor.fetchone()
    conn.close()

    if not user or not verify_password(password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if not user["is_active"]:
        raise HTTPException(status_code=403, detail="Account is deactivated. Contact your administrator.")

    user_dict = {
        "id": user["id"],
        "username": user["username"],
        "full_name": user["full_name"],
        "role": user["role"],
        "email": user["email"],
    }
    token = create_access_token(user_dict)
    logger.info(f"User signed in: {user['username']}")

    return {
        "success": True,
        "user": user_dict,
        "token": token,
        "message": f"Welcome back, {user['full_name']}!",
    }


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}


@router.get("/users")
def get_all_users(
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, full_name, role, email, is_active, created_at FROM users ORDER BY id ASC")
    users = [dict(u) for u in cursor.fetchall()]
    conn.close()
    return users


@router.put("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    data: RoleUpdateRequest,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner"])),
):
    role = _normalize_role(data.role)
    if data.role.strip().lower() not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {', '.join(VALID_ROLES)}")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE id = ?", (user_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="User not found.")

    if data.is_active is not None:
        cursor.execute("UPDATE users SET role = ?, is_active = ? WHERE id = ?", (role, int(bool(data.is_active)), user_id))
    else:
        cursor.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    conn.commit()
    cursor.execute("SELECT id, username, full_name, role, email, is_active, created_at FROM users WHERE id = ?", (user_id,))
    updated = dict(cursor.fetchone())
    conn.close()
    return updated
