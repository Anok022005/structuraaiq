"""
STRUCTURA AI VISION — Construction Object & PPE Model Fine-Tuning & Evaluation Script.

Trains and validates an Ultralytics YOLO model on a construction-specific dataset
(e.g., Construction Site Safety / PPE / Heavy Equipment / Materials in YOLO format).

Dataset YAML structure expected:
  path: ./datasets/structura_construction
  train: images/train
  val: images/val
  test: images/test
  names:
    0: worker
    1: helmet
    2: no_helmet
    3: safety_vest
    4: no_safety_vest
    5: safety_shoes
    6: crane
    7: excavator
    8: bulldozer
    9: truck
    10: concrete_mixer
    11: scaffolding
    12: cement_bags
    13: bricks
    14: steel_rebar
    15: pipes
"""
import argparse
import json
from pathlib import Path
from backend.config import MODEL_DIR, VISION_CUSTOM_MODEL_PATH, logger


def train_and_validate(data_yaml: str, base_weights: str = "yolo11n.pt", epochs: int = 50, imgsz: int = 640, batch: int = 16):
    from ultralytics import YOLO

    yaml_path = Path(data_yaml)
    if not yaml_path.exists():
        raise FileNotFoundError(f"Dataset config not found: {yaml_path}")

    logger.info(f"Starting YOLO fine-tuning with base={base_weights}, data={yaml_path}, epochs={epochs}")
    model = YOLO(base_weights)

    results = model.train(
        data=str(yaml_path),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        project=str(MODEL_DIR / "vision_runs"),
        name="structura_construction",
        exist_ok=True,
    )

    # Validate on validation/test split
    metrics = model.val(data=str(yaml_path), split="val")
    eval_summary = {
        "precision": round(float(metrics.box.mp), 4),
        "recall": round(float(metrics.box.mr), 4),
        "mAP50": round(float(metrics.box.map50), 4),
        "mAP50_95": round(float(metrics.box.map), 4),
    }

    best_pt = Path(results.save_dir) / "weights" / "best.pt"
    if best_pt.exists():
        import shutil
        shutil.copy2(best_pt, VISION_CUSTOM_MODEL_PATH)
        logger.info(f"Saved fine-tuned weights to {VISION_CUSTOM_MODEL_PATH}")

    metrics_file = MODEL_DIR / "vision_model_metrics.json"
    with open(metrics_file, "w", encoding="utf-8") as f:
        json.dump(eval_summary, f, indent=2)

    print("Validation Metrics:", json.dumps(eval_summary, indent=2))
    return eval_summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fine-tune Structura AI Vision YOLO model on construction dataset.")
    parser.add_argument("--data", required=True, help="Path to YOLO dataset.yaml")
    parser.add_argument("--weights", default="yolo11n.pt", help="Pretrained base weights")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    args = parser.parse_args()
    train_and_validate(args.data, args.weights, args.epochs, args.imgsz, args.batch)
