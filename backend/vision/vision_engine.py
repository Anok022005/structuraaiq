import uuid
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
from backend.config import (
    MODEL_DIR,
    VISION_CUSTOM_MODEL_PATH,
    VISION_BASE_MODEL,
    VISION_UPLOADS_DIR,
    VISION_CONFIDENCE_THRESHOLD,
    logger,
)

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog",
    "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella",
    "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle",
    "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich",
    "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book",
    "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
]

LABEL_CATEGORY_MAP = {
    "person": "worker",
    "worker": "worker",
    "helmet": "helmet",
    "hardhat": "helmet",
    "no_helmet": "no_helmet",
    "no-hardhat": "no_helmet",
    "safety_vest": "safety_vest",
    "vest": "safety_vest",
    "no_safety_vest": "no_safety_vest",
    "safety_shoes": "safety_shoes",
    "crane": "crane",
    "excavator": "excavator",
    "bulldozer": "bulldozer",
    "truck": "truck",
    "concrete_mixer": "concrete_mixer",
    "scaffolding": "scaffolding",
    "cement_bags": "cement_bags",
    "bricks": "bricks",
    "steel_rebar": "steel_rebar",
    "sand": "sand",
    "aggregate": "aggregate",
    "pipes": "pipes",
    "car": "vehicle",
    "bus": "vehicle",
    "motorcycle": "vehicle",
    "bicycle": "vehicle",
    "machinery": "construction_machinery",
}

EQUIPMENT_CATEGORIES = {"crane", "excavator", "bulldozer", "truck", "concrete_mixer", "vehicle", "construction_machinery"}
MATERIAL_CATEGORIES = {"cement_bags", "bricks", "steel_rebar", "sand", "aggregate", "pipes", "scaffolding"}


class StructuraVisionEngine:
    """
    Production Computer Vision Engine supporting both Ultralytics PyTorch (.pt)
    and ONNXRuntime (.onnx) + OpenCV for cross-platform reliability.
    Never fabricates detection results when inference fails.
    """

    def __init__(self):
        self._backend = None  # "ultralytics" or "onnx"
        self._pt_model = None
        self._onnx_sess = None
        self._onnx_input_name = None
        self._onnx_hw = (480, 640)
        self.model_name = "Uninitialized"
        self.model_version = "unknown"
        self.is_custom_construction_model = False

    def _ensure_model(self):
        if self._backend is not None:
            return

        custom_onnx = MODEL_DIR / "structura_construction_yolo.onnx"
        base_onnx = MODEL_DIR / "yolov8n.onnx"

        # Prefer lightweight ONNXRuntime when custom PyTorch (.pt) weights are not present (saves ~250MB RAM)
        if not VISION_CUSTOM_MODEL_PATH.exists() and (custom_onnx.exists() or base_onnx.exists()):
            import onnxruntime as ort

            onnx_path = custom_onnx if custom_onnx.exists() else base_onnx
            self._onnx_sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
            inp = self._onnx_sess.get_inputs()[0]
            self._onnx_input_name = inp.name
            ih = inp.shape[2] if isinstance(inp.shape[2], int) else 640
            iw = inp.shape[3] if isinstance(inp.shape[3], int) else 640
            self._onnx_hw = (ih, iw)
            self.model_name = onnx_path.name
            self.is_custom_construction_model = onnx_path == custom_onnx
            self.model_version = "custom-construction-onnx-v1" if self.is_custom_construction_model else "yolov8n-onnx-coco"
            self._backend = "onnx"
            logger.info(f"Loaded ONNXRuntime YOLO model: {onnx_path} (input {ih}x{iw})")
            return

        # Try Ultralytics PyTorch if custom .pt exists or no ONNX exists
        try:
            from ultralytics import YOLO
            if VISION_CUSTOM_MODEL_PATH.exists():
                self._pt_model = YOLO(str(VISION_CUSTOM_MODEL_PATH))
                self.model_name = VISION_CUSTOM_MODEL_PATH.name
                self.model_version = "custom-construction-pt-v1"
                self.is_custom_construction_model = True
                self._backend = "ultralytics"
                logger.info(f"Loaded custom PyTorch YOLO model: {VISION_CUSTOM_MODEL_PATH}")
                return
            if not base_onnx.exists():
                self._pt_model = YOLO(VISION_BASE_MODEL)
                self.model_name = Path(VISION_BASE_MODEL).name
                self.model_version = "ultralytics-pretrained-coco"
                self.is_custom_construction_model = False
                self._backend = "ultralytics"
                return
        except Exception as e:
            logger.warning(f"PyTorch/Ultralytics backend unavailable ({e}); using ONNXRuntime backend.")

        # Final ONNXRuntime fallback
        import onnxruntime as ort

        onnx_path = custom_onnx if custom_onnx.exists() else base_onnx
        if not onnx_path.exists():
            raise RuntimeError("No YOLO ONNX or PyTorch model weights found in backend/ml/models/.")

        self._onnx_sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
        inp = self._onnx_sess.get_inputs()[0]
        self._onnx_input_name = inp.name
        ih = inp.shape[2] if isinstance(inp.shape[2], int) else 640
        iw = inp.shape[3] if isinstance(inp.shape[3], int) else 640
        self._onnx_hw = (ih, iw)
        self.model_name = onnx_path.name
        self.is_custom_construction_model = onnx_path == custom_onnx
        self.model_version = "custom-construction-onnx-v1" if self.is_custom_construction_model else "yolov8n-onnx-coco"
        self._backend = "onnx"
        logger.info(f"Loaded ONNXRuntime YOLO model: {onnx_path} (input {ih}x{iw})")

    def _predict_frame(self, img_bgr: np.ndarray, conf_threshold: float) -> List[Dict[str, Any]]:
        import cv2

        self._ensure_model()

        if self._backend == "ultralytics":
            results = self._pt_model.predict(source=img_bgr, conf=conf_threshold, verbose=False)
            dets: List[Dict[str, Any]] = []
            if results and len(results) > 0:
                r = results[0]
                names = r.names or {}
                if r.boxes is not None:
                    for box in r.boxes:
                        cls_id = int(box.cls[0].item())
                        raw_label = str(names.get(cls_id, f"class_{cls_id}")).lower()
                        category = LABEL_CATEGORY_MAP.get(raw_label, raw_label)
                        conf = round(float(box.conf[0].item()), 4)
                        x1, y1, x2, y2 = [round(float(v), 1) for v in box.xyxy[0].tolist()]
                        dets.append(
                            {
                                "frame_number": 0,
                                "timestamp_sec": 0.0,
                                "track_id": None,
                                "category": category,
                                "raw_label": raw_label,
                                "confidence": conf,
                                "bbox": (x1, y1, x2, y2),
                                "ppe_status": "N/A",
                            }
                        )
            return dets

        # ONNXRuntime YOLO inference with letterbox & NMS
        orig_h, orig_w = img_bgr.shape[:2]
        in_h, in_w = self._onnx_hw
        scale = min(in_w / orig_w, in_h / orig_h)
        new_w, new_h = int(round(orig_w * scale)), int(round(orig_h * scale))
        resized = cv2.resize(img_bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        canvas = np.full((in_h, in_w, 3), 114, dtype=np.uint8)
        pad_x = (in_w - new_w) // 2
        pad_y = (in_h - new_h) // 2
        canvas[pad_y : pad_y + new_h, pad_x : pad_x + new_w] = resized

        rgb = cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        blob = np.transpose(rgb, (2, 0, 1))[None, ...]

        outputs = self._onnx_sess.run(None, {self._onnx_input_name: blob})[0]
        preds = np.squeeze(outputs, axis=0)
        if preds.shape[0] < preds.shape[1]:
            preds = preds.T  # (N, 4 + num_classes)

        boxes_xywh = preds[:, :4]
        scores_mat = preds[:, 4:]
        class_ids = np.argmax(scores_mat, axis=1)
        confidences = scores_mat[np.arange(len(preds)), class_ids]

        mask = confidences >= conf_threshold
        boxes_xywh = boxes_xywh[mask]
        confidences = confidences[mask]
        class_ids = class_ids[mask]

        if len(boxes_xywh) == 0:
            return []

        nms_boxes = []
        for cx, cy, bw, bh in boxes_xywh:
            x1 = (cx - bw / 2.0 - pad_x) / scale
            y1 = (cy - bh / 2.0 - pad_y) / scale
            w_orig = bw / scale
            h_orig = bh / scale
            nms_boxes.append([float(x1), float(y1), float(w_orig), float(h_orig)])

        indices = cv2.dnn.NMSBoxes(nms_boxes, confidences.tolist(), conf_threshold, 0.45)
        dets = []
        if len(indices) > 0:
            for idx in np.array(indices).flatten():
                bx, by, bw, bh = nms_boxes[idx]
                x1 = round(max(0.0, bx), 1)
                y1 = round(max(0.0, by), 1)
                x2 = round(min(float(orig_w), bx + bw), 1)
                y2 = round(min(float(orig_h), by + bh), 1)
                cid = int(class_ids[idx])
                raw_label = COCO_CLASSES[cid] if cid < len(COCO_CLASSES) else f"class_{cid}"
                category = LABEL_CATEGORY_MAP.get(raw_label, raw_label)
                dets.append(
                    {
                        "frame_number": 0,
                        "timestamp_sec": 0.0,
                        "track_id": None,
                        "category": category,
                        "raw_label": raw_label,
                        "confidence": round(float(confidences[idx]), 4),
                        "bbox": (x1, y1, x2, y2),
                        "ppe_status": "N/A",
                    }
                )
        return dets

    @staticmethod
    def assess_image_quality(img_bgr: np.ndarray) -> List[str]:
        import cv2

        warnings = []
        h, w = img_bgr.shape[:2]
        if w < 320 or h < 240:
            warnings.append(f"Low image resolution ({w}x{h}); small objects or PPE may be unverified.")
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        mean_bright = float(np.mean(gray))
        if blur_var < 40.0:
            warnings.append(f"Motion blur or low sharpness detected (Laplacian={blur_var:.1f}).")
        if mean_bright < 45.0:
            warnings.append(f"Poor / low lighting conditions (brightness={mean_bright:.1f}/255).")
        elif mean_bright > 235.0:
            warnings.append(f"Overexposed / high glare lighting (brightness={mean_bright:.1f}/255).")
        return warnings

    @staticmethod
    def _box_center_in_region(inner: Tuple[float, float, float, float], region: Tuple[float, float, float, float]) -> bool:
        cx = (inner[0] + inner[2]) / 2.0
        cy = (inner[1] + inner[3]) / 2.0
        return region[0] <= cx <= region[2] and region[1] <= cy <= region[3]

    def _evaluate_ppe_for_workers(
        self,
        detections: List[Dict[str, Any]],
        quality_warnings: List[str],
    ) -> Tuple[int, int, int, int]:
        workers = [d for d in detections if d["category"] == "worker"]
        helmets = [d for d in detections if d["category"] == "helmet"]
        no_helmets = [d for d in detections if d["category"] == "no_helmet"]
        vests = [d for d in detections if d["category"] == "safety_vest"]
        no_vests = [d for d in detections if d["category"] == "no_safety_vest"]

        compliant = 0
        missing = 0
        uncertain = 0

        for w in workers:
            x1, y1, x2, y2 = w["bbox"]
            bw = x2 - x1
            bh = y2 - y1

            if bh < 60 or bw < 25 or len(quality_warnings) > 0:
                w["ppe_status"] = "Uncertain / Unverified (Resolution or Lighting)"
                uncertain += 1
                continue

            if not self.is_custom_construction_model:
                w["ppe_status"] = "Unverified (Requires Construction PPE Model / Human Check)"
                uncertain += 1
                continue

            head_roi = (x1, y1, x2, y1 + bh * 0.35)
            torso_roi = (x1, y1 + bh * 0.20, x2, y1 + bh * 0.75)

            has_helmet = any(self._box_center_in_region(h["bbox"], head_roi) for h in helmets)
            missing_helmet = any(self._box_center_in_region(nh["bbox"], head_roi) for nh in no_helmets)
            has_vest = any(self._box_center_in_region(v["bbox"], torso_roi) for v in vests)
            missing_vest = any(self._box_center_in_region(nv["bbox"], torso_roi) for nv in no_vests)

            if missing_helmet or missing_vest:
                reasons = []
                if missing_helmet:
                    reasons.append("No Helmet")
                if missing_vest:
                    reasons.append("No Safety Vest")
                w["ppe_status"] = f"Potential Violation ({', '.join(reasons)})"
                missing += 1
            elif has_helmet and has_vest:
                w["ppe_status"] = "PPE Compliant (Helmet + Vest)"
                compliant += 1
            else:
                w["ppe_status"] = "Uncertain / Unverified"
                uncertain += 1

        return len(workers), compliant, missing, uncertain

    @staticmethod
    def _infer_site_activity(detections: List[Dict[str, Any]]) -> str:
        cats = {d["category"] for d in detections}
        worker_count = sum(1 for d in detections if d["category"] == "worker")
        has_heavy = bool(cats & {"excavator", "bulldozer", "crane", "concrete_mixer"})
        has_truck = "truck" in cats
        has_materials = bool(cats & MATERIAL_CATEGORIES)

        activities = []
        if "excavator" in cats or "bulldozer" in cats:
            activities.append("Excavation / Earthwork")
        if "concrete_mixer" in cats:
            activities.append("Concrete Pouring / Mixing")
        if has_truck and (has_materials or worker_count > 0):
            activities.append("Material Transportation")
        if has_heavy:
            activities.append("Heavy Machinery Operation")
        if "bricks" in cats or "scaffolding" in cats:
            activities.append("Masonry / Structural Construction")
        if not activities and worker_count >= 2:
            activities.append("Active Site Workforce Operations")

        return ", ".join(activities) if activities else "Insufficient Visual Evidence"

    @staticmethod
    def _draw_annotations(img_bgr: np.ndarray, detections: List[Dict[str, Any]]) -> np.ndarray:
        import cv2

        annotated = img_bgr.copy()
        for d in detections:
            x1, y1, x2, y2 = [int(v) for v in d["bbox"]]
            cat = d["category"]
            conf = d["confidence"]
            ppe = d.get("ppe_status", "N/A")

            if "Violation" in ppe:
                color = (48, 59, 239)
            elif "Compliant" in ppe:
                color = (129, 185, 16)
            elif cat in EQUIPMENT_CATEGORIES:
                color = (246, 130, 59)
            elif cat in MATERIAL_CATEGORIES:
                color = (11, 158, 245)
            else:
                color = (138, 114, 91)

            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
            label = f"{cat} {conf*100:.0f}%"
            if d.get("track_id") is not None:
                label = f"#{d['track_id']} {label}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(annotated, (x1, max(0, y1 - th - 8)), (x1 + tw + 6, y1), color, -1)
            cv2.putText(annotated, label, (x1 + 3, max(12, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        return annotated

    def analyze_image(self, image_path: Path, conf_threshold: float = VISION_CONFIDENCE_THRESHOLD) -> Dict[str, Any]:
        import cv2

        img_bgr = cv2.imread(str(image_path))
        if img_bgr is None:
            raise ValueError("Unable to decode uploaded image file.")

        quality_warnings = self.assess_image_quality(img_bgr)
        detections = self._predict_frame(img_bgr, conf_threshold)

        workers_cnt, compliant_cnt, missing_cnt, uncertain_cnt = self._evaluate_ppe_for_workers(detections, quality_warnings)
        verifiable_workers = compliant_cnt + missing_cnt
        compliance_pct = round((compliant_cnt / verifiable_workers) * 100.0, 1) if verifiable_workers > 0 else None

        annotated_img = self._draw_annotations(img_bgr, detections)
        annotated_filename = f"annotated_{uuid.uuid4().hex}.jpg"
        cv2.imwrite(str(VISION_UPLOADS_DIR / annotated_filename), annotated_img)

        category_counts: Dict[str, int] = {}
        for d in detections:
            category_counts[d["category"]] = category_counts.get(d["category"], 0) + 1

        return {
            "model_name": self.model_name,
            "model_version": self.model_version,
            "is_custom_construction_model": self.is_custom_construction_model,
            "confidence_threshold": conf_threshold,
            "annotated_filename": annotated_filename,
            "detections": detections,
            "total_objects": len(detections),
            "workers_detected": workers_cnt,
            "ppe_compliant_count": compliant_cnt,
            "ppe_missing_count": missing_cnt,
            "ppe_uncertain_count": uncertain_cnt,
            "safety_compliance_percent": compliance_pct,
            "activity_summary": self._infer_site_activity(detections),
            "quality_warnings": quality_warnings,
            "category_counts": category_counts,
        }

    def compare_progress_images(self, prev_path: Path, curr_path: Path, conf_threshold: float = VISION_CONFIDENCE_THRESHOLD) -> Dict[str, Any]:
        import cv2

        prev_bgr = cv2.imread(str(prev_path))
        curr_bgr = cv2.imread(str(curr_path))
        if prev_bgr is None or curr_bgr is None:
            raise ValueError("Unable to decode previous or current comparison image.")

        h, w = curr_bgr.shape[:2]
        prev_resized = cv2.resize(prev_bgr, (w, h))

        prev_gray = cv2.cvtColor(prev_resized, cv2.COLOR_BGR2GRAY)
        curr_gray = cv2.cvtColor(curr_bgr, cv2.COLOR_BGR2GRAY)
        orb = cv2.ORB_create(nfeatures=1500)
        kp1, des1 = orb.detectAndCompute(prev_gray, None)
        kp2, des2 = orb.detectAndCompute(curr_gray, None)

        aligned_prev = prev_resized
        registration_method = "Direct Resize"
        if des1 is not None and des2 is not None and len(kp1) >= 10 and len(kp2) >= 10:
            bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
            matches = sorted(bf.match(des1, des2), key=lambda m: m.distance)
            if len(matches) >= 12:
                src_pts = np.float32([kp1[m.queryIdx].pt for m in matches[:60]]).reshape(-1, 1, 2)
                dst_pts = np.float32([kp2[m.trainIdx].pt for m in matches[:60]]).reshape(-1, 1, 2)
                H, _ = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
                if H is not None:
                    aligned_prev = cv2.warpPerspective(prev_resized, H, (w, h))
                    registration_method = "ORB + RANSAC Homography"

        diff = cv2.absdiff(cv2.GaussianBlur(aligned_prev, (5, 5), 0), cv2.GaussianBlur(curr_bgr, (5, 5), 0))
        diff_gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(diff_gray, 32, 255, cv2.THRESH_BINARY)
        kernel = np.ones((5, 5), np.uint8)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)

        changed_pixels = int(np.count_nonzero(thresh))
        total_pixels = max(1, w * h)
        visual_change_percent = round((changed_pixels / total_pixels) * 100.0, 2)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        highlighted_curr = curr_bgr.copy()
        significant_regions = 0
        for cnt in contours:
            if cv2.contourArea(cnt) > (total_pixels * 0.002):
                significant_regions += 1
                x, y, cw, ch = cv2.boundingRect(cnt)
                cv2.rectangle(highlighted_curr, (x, y), (x + cw, y + ch), (0, 140, 255), 2)

        composite = np.hstack([aligned_prev, highlighted_curr])
        cv2.putText(composite, "PREVIOUS SITE STATE", (16, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        cv2.putText(composite, f"CURRENT ({visual_change_percent}% VISUAL CHANGE)", (w + 16, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 180, 255), 2)

        annotated_filename = f"compare_{uuid.uuid4().hex}.jpg"
        cv2.imwrite(str(VISION_UPLOADS_DIR / annotated_filename), composite)

        curr_analysis = self.analyze_image(curr_path, conf_threshold=conf_threshold)

        return {
            "model_name": curr_analysis["model_name"],
            "model_version": curr_analysis["model_version"],
            "confidence_threshold": conf_threshold,
            "annotated_filename": annotated_filename,
            "visual_change_percent": visual_change_percent,
            "significant_change_regions": significant_regions,
            "registration_method": registration_method,
            "detections": curr_analysis["detections"],
            "total_objects": curr_analysis["total_objects"],
            "category_counts": curr_analysis["category_counts"],
            "activity_summary": curr_analysis["activity_summary"],
            "quality_warnings": curr_analysis["quality_warnings"],
            "progress_disclaimer": "Visual change percentage is an unverified computer-vision indicator and must be calibrated against WBS rules and site measurements.",
        }

    def analyze_video(self, video_path: Path, conf_threshold: float = VISION_CONFIDENCE_THRESHOLD) -> Dict[str, Any]:
        import cv2

        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            raise ValueError("Unable to open uploaded video file.")

        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        sample_interval = max(1, int(round(fps)))
        max_sampled_frames = 60

        self._ensure_model()
        all_detections: List[Dict[str, Any]] = []
        unique_tracks: Dict[int, str] = {}
        prev_tracks: List[Dict[str, Any]] = []
        next_track_id = 1
        best_frame_bgr = None
        best_frame_dets: List[Dict[str, Any]] = []
        sampled = 0
        frame_idx = 0

        while cap.isOpened() and sampled < max_sampled_frames:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % sample_interval == 0:
                timestamp_sec = round(frame_idx / fps, 2)
                frame_dets = self._predict_frame(frame, conf_threshold)

                # IoU-based lightweight multi-object tracker across sampled frames (or ByteTrack when PyTorch is active)
                new_prev_tracks = []
                for d in frame_dets:
                    d["frame_number"] = frame_idx
                    d["timestamp_sec"] = timestamp_sec
                    best_iou = 0.0
                    best_tid = None
                    x1, y1, x2, y2 = d["bbox"]
                    for pt in prev_tracks:
                        if pt["category"] != d["category"]:
                            continue
                        px1, py1, px2, py2 = pt["bbox"]
                        ix1, iy1 = max(x1, px1), max(y1, py1)
                        ix2, iy2 = min(x2, px2), min(y2, py2)
                        inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                        union = max(1.0, (x2 - x1) * (y2 - y1) + (px2 - px1) * (py2 - py1) - inter)
                        iou = inter / union
                        if iou > best_iou:
                            best_iou = iou
                            best_tid = pt["track_id"]
                    if best_iou >= 0.25 and best_tid is not None:
                        d["track_id"] = best_tid
                    else:
                        d["track_id"] = next_track_id
                        next_track_id += 1
                    unique_tracks[d["track_id"]] = d["category"]
                    new_prev_tracks.append(d)
                    all_detections.append(d)
                prev_tracks = new_prev_tracks

                if best_frame_bgr is None or len(frame_dets) > len(best_frame_dets):
                    best_frame_bgr = frame.copy()
                    best_frame_dets = frame_dets
                sampled += 1

            frame_idx += 1

        cap.release()

        annotated_filename = None
        if best_frame_bgr is not None:
            ann_frame = self._draw_annotations(best_frame_bgr, best_frame_dets)
            annotated_filename = f"video_keyframe_{uuid.uuid4().hex}.jpg"
            cv2.imwrite(str(VISION_UPLOADS_DIR / annotated_filename), ann_frame)

        workers_cnt, compliant_cnt, missing_cnt, uncertain_cnt = self._evaluate_ppe_for_workers(all_detections, [])
        category_counts: Dict[str, int] = {}
        for d in all_detections:
            category_counts[d["category"]] = category_counts.get(d["category"], 0) + 1

        return {
            "model_name": self.model_name,
            "model_version": self.model_version,
            "confidence_threshold": conf_threshold,
            "annotated_filename": annotated_filename,
            "frames_sampled": sampled,
            "total_frames": total_frames,
            "fps": round(fps, 2),
            "unique_tracked_objects": len(unique_tracks),
            "detections": all_detections,
            "total_objects": len(all_detections),
            "workers_detected": workers_cnt,
            "ppe_compliant_count": compliant_cnt,
            "ppe_missing_count": missing_cnt,
            "ppe_uncertain_count": uncertain_cnt,
            "safety_compliance_percent": None,
            "activity_summary": self._infer_site_activity(all_detections),
            "category_counts": category_counts,
        }


vision_engine = StructuraVisionEngine()
