import os
import uuid
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend.database import get_db
from backend.config import UPLOADS_DIR, ALLOWED_UPLOAD_EXTENSIONS, MAX_UPLOAD_BYTES
from backend.auth_utils import get_current_user, require_roles, verify_project_access

router = APIRouter(prefix="/api/documents", tags=["Documents & Blueprints"])


class DocumentCreate(BaseModel):
    project_id: int
    title: str
    file_category: str = "Blueprint"
    file_url: str
    file_size_kb: int = 0
    uploaded_by: Optional[str] = None


@router.get("")
def list_documents(project_id: Optional[int] = None, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        cursor.execute(
            """
            SELECT d.*, p.name as project_name
            FROM documents d
            JOIN projects p ON d.project_id = p.id
            WHERE d.project_id = ?
            ORDER BY d.id DESC
            """,
            (project_id,),
        )
    else:
        if current_user["role"] == "super_admin":
            cursor.execute("SELECT d.*, p.name as project_name FROM documents d JOIN projects p ON d.project_id = p.id ORDER BY d.id DESC")
        else:
            cursor.execute(
                """
                SELECT DISTINCT d.*, p.name as project_name
                FROM documents d
                JOIN projects p ON d.project_id = p.id
                LEFT JOIN project_members pm ON p.id = pm.project_id
                WHERE p.owner_id = ? OR pm.user_id = ?
                ORDER BY d.id DESC
                """,
                (current_user["id"], current_user["id"]),
            )
    docs = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return docs


@router.post("/upload")
async def upload_document(
    project_id: int = Form(...),
    title: str = Form(...),
    file_category: str = Form("Blueprint"),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)

    orig_name = Path(file.filename or "document").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        conn.close()
        raise HTTPException(status_code=400, detail="File exceeds maximum 10 MB upload limit.")

    safe_name = f"{uuid.uuid4().hex}_{orig_name.replace(' ', '_')}"
    dest = UPLOADS_DIR / safe_name
    with open(dest, "wb") as f:
        f.write(content)

    size_kb = max(1, round(len(content) / 1024))
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO documents (project_id, title, file_category, file_url, stored_filename, mime_type, file_size_kb, uploaded_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            title.strip() or orig_name,
            file_category,
            f"/api/documents/download/{safe_name}",
            safe_name,
            file.content_type or "application/octet-stream",
            size_kb,
            current_user["full_name"],
        ),
    )
    did = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (did,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.post("")
def create_document(
    data: DocumentCreate,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    verify_project_access(conn, current_user, data.project_id, write=True)
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO documents (project_id, title, file_category, file_url, file_size_kb, uploaded_by)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            data.project_id,
            data.title.strip(),
            data.file_category,
            data.file_url,
            data.file_size_kb,
            data.uploaded_by or current_user["full_name"],
        ),
    )
    did = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (did,))
    created = dict(cursor.fetchone())
    conn.close()
    return created


@router.get("/download/{stored_filename}")
def download_document(stored_filename: str, current_user: dict = Depends(get_current_user)):
    safe_name = Path(stored_filename).name
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id, title, mime_type FROM documents WHERE stored_filename = ?", (safe_name,))
    doc = cursor.fetchone()
    if not doc:
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found.")
    verify_project_access(conn, current_user, doc["project_id"], write=False)
    conn.close()

    file_path = UPLOADS_DIR / safe_name
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found on disk.")
    return FileResponse(path=file_path, media_type=doc["mime_type"] or "application/octet-stream", filename=safe_name.split("_", 1)[-1])


@router.delete("/{doc_id}")
def delete_document(
    doc_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id, stored_filename FROM documents WHERE id = ?", (doc_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Document not found")
    verify_project_access(conn, current_user, row["project_id"], write=True)

    if row["stored_filename"]:
        fpath = UPLOADS_DIR / Path(row["stored_filename"]).name
        if fpath.exists():
            try:
                os.remove(fpath)
            except OSError:
                pass

    cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_document_id": doc_id}
