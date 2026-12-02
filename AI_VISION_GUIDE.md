# STRUCTURA AI VISION — Setup, Model Architecture & Training Guide

## 1. Architecture Overview
- **Inference Engine**: `backend/vision/vision_engine.py` (`StructuraVisionEngine`)
  - Supports **Ultralytics YOLO PyTorch (`.pt`)** on unrestricted environments and **ONNXRuntime (`yolov8n.onnx` / custom `.onnx`) + OpenCV** as a fast CPU fallback.
  - **Image Quality Guardrails**: Computes Laplacian blur variance and mean brightness before flagging PPE status. Small, blurry, or low-light worker boxes are explicitly marked `Uncertain / Unverified` rather than fabricating violations.
  - **Before/After Progress Comparison**: Aligns previous and current site photographs via **ORB + RANSAC Homography** image registration, extracts morphological change contours, and generates a side-by-side highlighted visual change composite.
  - **Video Analysis Pipeline**: Asynchronous background worker (`threading.Thread` tracked in `vision_analyses`) sampling frames, performing multi-object IoU/ByteTrack tracking, and generating annotated keyframes.

---

## 2. Fine-Tuning on a Construction & PPE Dataset
Generic COCO models (`yolov8n.onnx`) detect `person`, `truck`, `car`, etc., and do **not** natively classify `helmet`, `safety_vest`, `excavator`, or `cement_bags`.

To enable full construction-specific & PPE detection:
1. Prepare a YOLO-format dataset (`dataset.yaml`) with classes:
   `worker`, `helmet`, `no_helmet`, `safety_vest`, `no_safety_vest`, `safety_shoes`, `crane`, `excavator`, `bulldozer`, `truck`, `concrete_mixer`, `scaffolding`, `cement_bags`, `bricks`, `steel_rebar`, `pipes`.
2. Run the training & validation script:
   ```bash
   python -m backend.vision.train_construction_yolo --data ./datasets/structura_construction/dataset.yaml --epochs 50
   ```
3. Export to ONNX if deploying on Windows environments with DLL restrictions:
   ```bash
   yolo export model=backend/ml/models/structura_construction_yolo.pt format=onnx imgsz=640
   ```
   Place the exported model at `backend/ml/models/structura_construction_yolo.onnx` (or `.pt`). `StructuraVisionEngine` will automatically detect and load it on startup.
