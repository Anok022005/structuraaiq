from fastapi import APIRouter, HTTPException
import json
from backend.config import METRICS_PATH
from backend.ml.model_trainer import train_and_evaluate_models

router = APIRouter(prefix="/api/evaluation", tags=["IEEE Research & Evaluation"])

def _get_metrics():
    if not METRICS_PATH.exists():
        return train_and_evaluate_models()
    try:
        with open(METRICS_PATH, "r") as f:
            return json.load(f)
    except Exception:
        return train_and_evaluate_models()

@router.get("/metrics")
def get_metrics():
    return _get_metrics()

@router.get("/baseline-comparison")
def get_baseline_comparison():
    m = _get_metrics()
    ml = m.get("ml_model", {})
    rule = m.get("rule_baseline", {})
    return {
        "research_question": "Can an AI-based risk model identify construction-task delay risk earlier or more accurately than a simple rule-based schedule check?",
        "conclusion": m.get("research_conclusion"),
        "comparison_table": [
            {
                "metric": "Overall Accuracy",
                "rule_based_baseline": f"{round(rule.get('accuracy', 0) * 100, 1)}%",
                "ai_random_forest": f"{round(ml.get('accuracy', 0) * 100, 1)}%",
                "delta": f"+{m.get('accuracy_improvement', 0)}%"
            },
            {
                "metric": "Precision (Weighted)",
                "rule_based_baseline": f"{round(rule.get('precision_weighted', 0) * 100, 1)}%",
                "ai_random_forest": f"{round(ml.get('precision_weighted', 0) * 100, 1)}%",
                "delta": f"+{round((ml.get('precision_weighted', 0) - rule.get('precision_weighted', 0)) * 100, 1)}%"
            },
            {
                "metric": "Recall (Weighted)",
                "rule_based_baseline": f"{round(rule.get('recall_weighted', 0) * 100, 1)}%",
                "ai_random_forest": f"{round(ml.get('recall_weighted', 0) * 100, 1)}%",
                "delta": f"+{round((ml.get('recall_weighted', 0) - rule.get('recall_weighted', 0)) * 100, 1)}%"
            },
            {
                "metric": "F1-Score (Weighted)",
                "rule_based_baseline": f"{round(rule.get('f1_weighted', 0) * 100, 1)}%",
                "ai_random_forest": f"{round(ml.get('f1_weighted', 0) * 100, 1)}%",
                "delta": f"+{m.get('f1_improvement', 0)}%"
            }
        ],
        "per_class_ml": ml.get("per_class", []),
        "classes": m.get("classes", ["Low Risk", "Medium Risk", "High Risk"])
    }

@router.get("/feature-importance")
def get_feature_importance():
    m = _get_metrics()
    return m.get("feature_importances", [])

@router.get("/confusion-matrices")
def get_confusion_matrices():
    m = _get_metrics()
    return {
        "classes": m.get("classes", ["Low Risk", "Medium Risk", "High Risk"]),
        "ml_confusion_matrix": m.get("ml_model", {}).get("confusion_matrix", []),
        "rule_confusion_matrix": m.get("rule_baseline", {}).get("confusion_matrix", [])
    }
