import os
import json
import uuid
import threading
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from backend.database import get_db
from backend.config import (
    VISION_UPLOADS_DIR,
    ALLOWED_VISION_IMAGE_EXTENSIONS,
    ALLOWED_VISION_VIDEO_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    MAX_VIDEO_UPLOAD_BYTES,
    VISION_CONFIDENCE_THRESHOLD,
    logger,
)
from backend.auth_utils import get_current_user, require_roles, verify_project_access
from backend.vision.vision_engine import vision_engine

router = APIRouter(prefix="/api/vision", tags=["Structura AI Vision"])


def _insert_detections(cursor, analysis_id: int, detections: list):
    for d in detections:
        x1, y1, x2, y2 = d["bbox"]
        cursor.execute(
            """
            INSERT INTO vision_detections (
                analysis_id, frame_number, timestamp_sec, track_id,
                category, raw_label, confidence, bbox_x1, bbox_y1, bbox_x2, bbox_y2, ppe_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                analysis_id,
                d.get("frame_number", 0),
                d.get("timestamp_sec", 0.0),
                d.get("track_id"),
                d["category"],
                d["raw_label"],
                d["confidence"],
                x1,
                y1,
                x2,
                y2,
                d.get("ppe_status", "N/A"),
            ),
        )


def _process_video_job(analysis_id: int, video_path: Path, conf_threshold: float):
    """Background worker that processes uploaded construction site video via YOLO + ByteTrack."""
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE vision_analyses SET status = 'processing' WHERE id = ?", (analysis_id,))
        conn.commit()

        result = vision_engine.analyze_video(video_path, conf_threshold=conf_threshold)
        ann_url = f"/api/vision/files/{result['annotated_filename']}" if result.get("annotated_filename") else None

        cursor.execute(
            """
            UPDATE vision_analyses SET
                status = 'completed',
                annotated_file_url = ?,
                model_name = ?,
                model_version = ?,
                total_objects = ?,
                workers_detected = ?,
                ppe_compliant_count = ?,
                ppe_missing_count = ?,
                ppe_uncertain_count = ?,
                activity_summary = ?,
                summary_json = ?
            WHERE id = ?
            """,
            (
                ann_url,
                result["model_name"],
                result["model_version"],
                result["total_objects"],
                result["workers_detected"],
                result["ppe_compliant_count"],
                result["ppe_missing_count"],
                result["ppe_uncertain_count"],
                result["activity_summary"],
                json.dumps(
                    {
                        "frames_sampled": result["frames_sampled"],
                        "total_frames": result["total_frames"],
                        "fps": result["fps"],
                        "unique_tracked_objects": result["unique_tracked_objects"],
                        "category_counts": result["category_counts"],
                    }
                ),
                analysis_id,
            ),
        )
        _insert_detections(cursor, analysis_id, result["detections"])
        conn.commit()
    except Exception as exc:
        logger.exception(f"Video analysis job {analysis_id} failed: {exc}")
        cursor.execute(
            "UPDATE vision_analyses SET status = 'failed', error_message = ? WHERE id = ?",
            (str(exc), analysis_id),
        )
        conn.commit()
    finally:
        conn.close()


@router.post("/images/analyze")
async def analyze_image_endpoint(
    project_id: int = Form(...),
    analysis_type: str = Form("image_detection"),
    confidence_threshold: float = Form(VISION_CONFIDENCE_THRESHOLD),
    task_id: Optional[int] = Form(None),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    if analysis_type not in ("image_detection", "ppe_safety", "material_equipment"):
        analysis_type = "image_detection"
    conf = max(0.1, min(0.95, float(confidence_threshold)))

    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)

    orig_name = Path(file.filename or "site_image.jpg").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_VISION_IMAGE_EXTENSIONS:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Invalid image format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VISION_IMAGE_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        conn.close()
        raise HTTPException(status_code=400, detail="Image exceeds 10 MB size limit.")

    stored_name = f"orig_{uuid.uuid4().hex}{ext}"
    stored_path = VISION_UPLOADS_DIR / stored_name
    with open(stored_path, "wb") as f:
        f.write(content)

    try:
        res = vision_engine.analyze_image(stored_path, conf_threshold=conf)
    except Exception as exc:
        conn.close()
        logger.exception(f"Image inference failed: {exc}")
        raise HTTPException(status_code=500, detail=f"Computer vision inference failed: {exc}")

    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO vision_analyses (
            project_id, user_id, task_id, analysis_type, status,
            original_filename, original_file_url, annotated_file_url,
            model_name, model_version, confidence_threshold,
            total_objects, workers_detected, ppe_compliant_count, ppe_missing_count, ppe_uncertain_count,
            safety_compliance_percent, activity_summary, quality_warnings, summary_json
        ) VALUES (?, ?, ?, ?, 'completed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            current_user["id"],
            task_id,
            analysis_type,
            orig_name,
            f"/api/vision/files/{stored_name}",
            f"/api/vision/files/{res['annotated_filename']}",
            res["model_name"],
            res["model_version"],
            conf,
            res["total_objects"],
            res["workers_detected"],
            res["ppe_compliant_count"],
            res["ppe_missing_count"],
            res["ppe_uncertain_count"],
            res["safety_compliance_percent"],
            res["activity_summary"],
            json.dumps(res["quality_warnings"]),
            json.dumps({"category_counts": res["category_counts"], "is_custom_model": res["is_custom_construction_model"]}),
        ),
    )
    aid = cursor.lastrowid
    _insert_detections(cursor, aid, res["detections"])
    conn.commit()

    cursor.execute("SELECT * FROM vision_analyses WHERE id = ?", (aid,))
    record = dict(cursor.fetchone())
    conn.close()

    record["detections"] = res["detections"]
    record["quality_warnings"] = res["quality_warnings"]
    record["category_counts"] = res["category_counts"]
    return record


@router.post("/videos/analyze")
async def analyze_video_endpoint(
    project_id: int = Form(...),
    confidence_threshold: float = Form(VISION_CONFIDENCE_THRESHOLD),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conf = max(0.1, min(0.95, float(confidence_threshold)))
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)

    orig_name = Path(file.filename or "site_video.mp4").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_VISION_VIDEO_EXTENSIONS:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Invalid video format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_VISION_VIDEO_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_VIDEO_UPLOAD_BYTES:
        conn.close()
        raise HTTPException(status_code=400, detail="Video exceeds 100 MB size limit.")

    stored_name = f"vid_{uuid.uuid4().hex}{ext}"
    stored_path = VISION_UPLOADS_DIR / stored_name
    with open(stored_path, "wb") as f:
        f.write(content)

    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO vision_analyses (
            project_id, user_id, analysis_type, status,
            original_filename, original_file_url,
            model_name, model_version, confidence_threshold
        ) VALUES (?, ?, 'video_analysis', 'queued', ?, ?, 'pending', 'pending', ?)
        """,
        (project_id, current_user["id"], orig_name, f"/api/vision/files/{stored_name}", conf),
    )
    aid = cursor.lastrowid
    conn.commit()
    cursor.execute("SELECT * FROM vision_analyses WHERE id = ?", (aid,))
    record = dict(cursor.fetchone())
    conn.close()

    threading.Thread(target=_process_video_job, args=(aid, stored_path, conf), daemon=True).start()
    return record


@router.post("/progress/compare")
async def compare_progress_endpoint(
    project_id: int = Form(...),
    confidence_threshold: float = Form(VISION_CONFIDENCE_THRESHOLD),
    task_id: Optional[int] = Form(None),
    previous_image: UploadFile = File(...),
    current_image: UploadFile = File(...),
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conf = max(0.1, min(0.95, float(confidence_threshold)))
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=True)

    prev_ext = Path(previous_image.filename or "prev.jpg").suffix.lower()
    curr_ext = Path(current_image.filename or "curr.jpg").suffix.lower()
    if prev_ext not in ALLOWED_VISION_IMAGE_EXTENSIONS or curr_ext not in ALLOWED_VISION_IMAGE_EXTENSIONS:
        conn.close()
        raise HTTPException(status_code=400, detail="Both previous and current files must be valid images.")

    prev_bytes = await previous_image.read()
    curr_bytes = await current_image.read()
    if len(prev_bytes) > MAX_UPLOAD_BYTES or len(curr_bytes) > MAX_UPLOAD_BYTES:
        conn.close()
        raise HTTPException(status_code=400, detail="Each image must be under 10 MB.")

    prev_name = f"prev_{uuid.uuid4().hex}{prev_ext}"
    curr_name = f"curr_{uuid.uuid4().hex}{curr_ext}"
    prev_path = VISION_UPLOADS_DIR / prev_name
    curr_path = VISION_UPLOADS_DIR / curr_name
    with open(prev_path, "wb") as f:
        f.write(prev_bytes)
    with open(curr_path, "wb") as f:
        f.write(curr_bytes)

    try:
        res = vision_engine.compare_progress_images(prev_path, curr_path, conf_threshold=conf)
    except Exception as exc:
        conn.close()
        logger.exception(f"Progress comparison failed: {exc}")
        raise HTTPException(status_code=500, detail=f"Image comparison failed: {exc}")

    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO vision_analyses (
            project_id, user_id, task_id, analysis_type, status,
            original_filename, original_file_url, annotated_file_url, secondary_file_url,
            model_name, model_version, confidence_threshold,
            total_objects, visual_change_percent, activity_summary, quality_warnings, summary_json
        ) VALUES (?, ?, ?, 'progress_compare', 'completed', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            project_id,
            current_user["id"],
            task_id,
            f"{previous_image.filename} vs {current_image.filename}",
            f"/api/vision/files/{curr_name}",
            f"/api/vision/files/{res['annotated_filename']}",
            f"/api/vision/files/{prev_name}",
            res["model_name"],
            res["model_version"],
            conf,
            res["total_objects"],
            res["visual_change_percent"],
            res["activity_summary"],
            json.dumps(res["quality_warnings"]),
            json.dumps(
                {
                    "category_counts": res["category_counts"],
                    "significant_change_regions": res["significant_change_regions"],
                    "registration_method": res["registration_method"],
                    "progress_disclaimer": res["progress_disclaimer"],
                }
            ),
        ),
    )
    aid = cursor.lastrowid
    _insert_detections(cursor, aid, res["detections"])
    conn.commit()
    cursor.execute("SELECT * FROM vision_analyses WHERE id = ?", (aid,))
    record = dict(cursor.fetchone())
    conn.close()
    return record


@router.get("/analyses")
def list_vision_analyses(
    project_id: Optional[int] = None,
    analysis_type: Optional[str] = None,
    category: Optional[str] = None,
    min_confidence: Optional[float] = Query(None, ge=0.0, le=1.0),
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db()
    cursor = conn.cursor()

    query = """
        SELECT DISTINCT va.*, p.name as project_name
        FROM vision_analyses va
        JOIN projects p ON va.project_id = p.id
        LEFT JOIN project_members pm ON p.id = pm.project_id
        WHERE 1=1
    """
    params = []

    if current_user["role"] != "super_admin":
        query += " AND (p.owner_id = ? OR pm.user_id = ?)"
        params.extend([current_user["id"], current_user["id"]])

    if project_id is not None:
        verify_project_access(conn, current_user, project_id, write=False)
        query += " AND va.project_id = ?"
        params.append(project_id)
    if analysis_type:
        query += " AND va.analysis_type = ?"
        params.append(analysis_type)
    if date_from:
        query += " AND DATE(va.created_at) >= ?"
        params.append(date_from)
    if date_to:
        query += " AND DATE(va.created_at) <= ?"
        params.append(date_to)
    if category:
        query += " AND EXISTS (SELECT 1 FROM vision_detections vd WHERE vd.analysis_id = va.id AND vd.category = ?)"
        params.append(category)
    if min_confidence is not None:
        query += " AND EXISTS (SELECT 1 FROM vision_detections vd WHERE vd.analysis_id = va.id AND vd.confidence >= ?)"
        params.append(min_confidence)

    query += " ORDER BY va.id DESC LIMIT 100"
    cursor.execute(query, params)
    rows = []
    for r in cursor.fetchall():
        d = dict(r)
        for jf in ("quality_warnings", "summary_json"):
            try:
                d[jf] = json.loads(d[jf]) if d[jf] else ({} if jf == "summary_json" else [])
            except Exception:
                pass
        rows.append(d)
    conn.close()
    return rows


@router.get("/analyses/{analysis_id}")
def get_vision_analysis_detail(analysis_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT va.*, p.name as project_name FROM vision_analyses va JOIN projects p ON va.project_id = p.id WHERE va.id = ?", (analysis_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    verify_project_access(conn, current_user, row["project_id"], write=False)

    record = dict(row)
    for jf in ("quality_warnings", "summary_json"):
        try:
            record[jf] = json.loads(record[jf]) if record[jf] else ({} if jf == "summary_json" else [])
        except Exception:
            pass

    cursor.execute("SELECT * FROM vision_detections WHERE analysis_id = ? ORDER BY frame_number ASC, confidence DESC", (analysis_id,))
    record["detections"] = [dict(d) for d in cursor.fetchall()]
    conn.close()
    return record


@router.post("/analyses/{analysis_id}/verify")
def verify_vision_analysis(
    analysis_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id FROM vision_analyses WHERE id = ?", (analysis_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    verify_project_access(conn, current_user, row["project_id"], write=True)

    cursor.execute(
        "UPDATE vision_analyses SET human_verified = 1, verified_by = ? WHERE id = ?",
        (current_user["full_name"], analysis_id),
    )
    conn.commit()
    conn.close()
    return {"success": True, "analysis_id": analysis_id, "verified_by": current_user["full_name"]}


@router.post("/analyses/{analysis_id}/retry")
def retry_failed_vision_analysis(
    analysis_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager", "site_engineer"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM vision_analyses WHERE id = ?", (analysis_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    verify_project_access(conn, current_user, row["project_id"], write=True)

    if row["analysis_type"] != "video_analysis":
        conn.close()
        raise HTTPException(status_code=400, detail="Only queued/failed video jobs can be retried.")

    filename = Path(row["original_file_url"]).name
    video_path = VISION_UPLOADS_DIR / filename
    if not video_path.exists():
        conn.close()
        raise HTTPException(status_code=404, detail="Source video file no longer exists on disk.")

    cursor.execute("UPDATE vision_analyses SET status = 'queued', error_message = NULL WHERE id = ?", (analysis_id,))
    conn.commit()
    conn.close()
    threading.Thread(target=_process_video_job, args=(analysis_id, video_path, float(row["confidence_threshold"])), daemon=True).start()
    return {"success": True, "analysis_id": analysis_id, "status": "queued"}


@router.get("/projects/{project_id}/analytics")
def get_project_vision_analytics(project_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    verify_project_access(conn, current_user, project_id, write=False)
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT
            COUNT(*) as total_analyses,
            SUM(CASE WHEN analysis_type != 'video_analysis' THEN 1 ELSE 0 END) as total_images,
            SUM(CASE WHEN analysis_type = 'video_analysis' THEN 1 ELSE 0 END) as total_videos,
            COALESCE(SUM(total_objects), 0) as total_objects_detected,
            COALESCE(SUM(workers_detected), 0) as total_workers_detected,
            COALESCE(SUM(ppe_compliant_count), 0) as total_ppe_compliant,
            COALESCE(SUM(ppe_missing_count), 0) as total_ppe_missing,
            COALESCE(SUM(ppe_uncertain_count), 0) as total_ppe_uncertain,
            SUM(CASE WHEN analysis_type = 'progress_compare' THEN 1 ELSE 0 END) as progress_comparisons
        FROM vision_analyses
        WHERE project_id = ? AND status = 'completed'
        """,
        (project_id,),
    )
    agg = dict(cursor.fetchone())

    verifiable = (agg["total_ppe_compliant"] or 0) + (agg["total_ppe_missing"] or 0)
    agg["ppe_compliance_percent"] = round((agg["total_ppe_compliant"] / verifiable) * 100.0, 1) if verifiable > 0 else None

    cursor.execute(
        """
        SELECT vd.category, COUNT(*) as count, ROUND(AVG(vd.confidence) * 100, 1) as avg_confidence_pct
        FROM vision_detections vd
        JOIN vision_analyses va ON vd.analysis_id = va.id
        WHERE va.project_id = ? AND va.status = 'completed'
        GROUP BY vd.category
        ORDER BY count DESC
        """,
        (project_id,),
    )
    agg["category_breakdown"] = [dict(r) for r in cursor.fetchall()]
    conn.close()
    return agg


@router.get("/files/{filename}")
def serve_vision_file(filename: str, current_user: dict = Depends(get_current_user)):
    safe_name = Path(filename).name
    file_path = VISION_UPLOADS_DIR / safe_name
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Vision file not found.")

    conn = get_db()
    cursor = conn.cursor()
    url_ref = f"/api/vision/files/{safe_name}"
    cursor.execute(
        "SELECT project_id FROM vision_analyses WHERE original_file_url = ? OR annotated_file_url = ? OR secondary_file_url = ? LIMIT 1",
        (url_ref, url_ref, url_ref),
    )
    row = cursor.fetchone()
    if row:
        verify_project_access(conn, current_user, row["project_id"], write=False)
    conn.close()
    return FileResponse(path=file_path)


@router.delete("/analyses/{analysis_id}")
def delete_vision_analysis(
    analysis_id: int,
    current_user: dict = Depends(require_roles(["super_admin", "project_owner", "project_manager"])),
):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT project_id, original_file_url, annotated_file_url, secondary_file_url FROM vision_analyses WHERE id = ?", (analysis_id,))
    row = cursor.fetchone()
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Vision analysis not found")
    verify_project_access(conn, current_user, row["project_id"], write=True)

    for col in ("original_file_url", "annotated_file_url", "secondary_file_url"):
        if row[col]:
            fpath = VISION_UPLOADS_DIR / Path(row[col]).name
            if fpath.exists():
                try:
                    os.remove(fpath)
                except OSError:
                    pass

    cursor.execute("DELETE FROM vision_analyses WHERE id = ?", (analysis_id,))
    conn.commit()
    conn.close()
    return {"success": True, "deleted_analysis_id": analysis_id}
