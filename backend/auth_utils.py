import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Iterable
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from backend.config import JWT_SECRET, ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES
from backend.database import get_db

security_scheme = HTTPBearer(auto_error=False)

ROLE_LABELS = {
    "super_admin": "Super Admin",
    "project_owner": "Project Owner",
    "project_manager": "Project Manager",
    "site_engineer": "Site Engineer",
    "finance_manager": "Finance Manager",
    "client_viewer": "Client / Viewer",
}

ROLE_HIERARCHY = {
    "super_admin": 6,
    "project_owner": 5,
    "project_manager": 4,
    "finance_manager": 3,
    "site_engineer": 2,
    "client_viewer": 1,
}


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 260_000)
    return f"pbkdf2_sha256${salt}${dk.hex()}"


def verify_password(plain_password: str, stored_hash: str) -> bool:
    """Verify a password against a stored PBKDF2-SHA256 hash."""
    if not stored_hash:
        return False
    if stored_hash.startswith("pbkdf2_sha256$"):
        try:
            _, salt, hex_hash = stored_hash.split("$", 2)
            dk = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), 260_000)
            return hmac.compare_digest(dk.hex(), hex_hash)
        except ValueError:
            return False
    # Reject unhashed passwords in production
    return False


def create_access_token(user_dict: dict, expires_minutes: int = ACCESS_TOKEN_EXPIRE_MINUTES) -> str:
    """Generate a signed JWT access token."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload = {
        "sub": str(user_dict["id"]),
        "username": user_dict["username"],
        "role": user_dict["role"],
        "exp": expire,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def get_current_user(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme)) -> dict:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload.")

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, username, full_name, role, email, is_active, created_at FROM users WHERE id = ?",
        (int(user_id),),
    )
    row = cursor.fetchone()
    conn.close()

    if not row:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account no longer exists.")
    user = dict(row)
    if not user.get("is_active", 1):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is deactivated.")
    return user


def require_roles(allowed_roles: Iterable[str]):
    """FastAPI dependency factory to enforce role-based access control."""
    allowed_set = set(allowed_roles)

    def _checker(user: dict = Depends(get_current_user)) -> dict:
        if user["role"] not in allowed_set and user["role"] != "super_admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Role '{user['role']}' cannot perform this action.",
            )
        return user

    return _checker


def verify_project_access(conn, user: dict, project_id: int, write: bool = False) -> dict:
    """
    Ensures the user owns the project, is a member of the project, or is super_admin.
    Also enforces read-only restrictions for client_viewer.
    """
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    proj = cursor.fetchone()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")

    proj_dict = dict(proj)
    if user["role"] == "super_admin":
        return proj_dict

    is_owner = proj_dict["owner_id"] == user["id"]
    cursor.execute(
        "SELECT project_role FROM project_members WHERE project_id = ? AND user_id = ?",
        (project_id, user["id"]),
    )
    member = cursor.fetchone()

    if not is_owner and not member:
        raise HTTPException(status_code=403, detail="Access denied to this project workspace.")

    if write and user["role"] == "client_viewer":
        raise HTTPException(status_code=403, detail="Client / Viewer accounts have read-only access.")

    return proj_dict
