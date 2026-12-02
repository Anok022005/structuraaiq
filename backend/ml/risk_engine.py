import json
import joblib
import numpy as np
import pandas as pd
from datetime import datetime, date
from backend.config import MODEL_PATH, METRICS_PATH
from backend.ml.model_trainer import FEATURE_COLUMNS

class ConstructionRiskEngine:
    def __init__(self):
        self.model = None
        self.metrics = None
        self._load_model()

    def _load_model(self):
        try:
            if MODEL_PATH.exists():
                self.model = joblib.load(MODEL_PATH)
            if METRICS_PATH.exists():
                with open(METRICS_PATH, "r") as f:
                    self.metrics = json.load(f)
        except Exception as e:
            print(f"Warning: Failed to load ML model: {e}")

    def compute_features(self, task_data: dict) -> dict:
        """
        Extracts and normalizes features from task, progress, material, and resource data.
        """
        # Duration & Timeline
        planned_duration = max(1, int(task_data.get("planned_duration_days", 10)))
        actual_progress = float(task_data.get("progress_percent", 0.0))

        # Calculate days elapsed
        planned_start_str = task_data.get("planned_start")
        planned_end_str = task_data.get("planned_end")
        
        today = date.today()
        if planned_start_str:
            try:
                p_start = datetime.strptime(str(planned_start_str)[:10], "%Y-%m-%d").date()
                days_since_start = (today - p_start).days
            except Exception:
                days_since_start = int(planned_duration * 0.5)
        else:
            days_since_start = int(planned_duration * 0.5)

        days_elapsed_ratio = round(max(0.05, min(2.0, days_since_start / planned_duration)), 2)

        # Expected progress (based on elapsed ratio)
        expected_progress = round(min(100.0, max(0.0, days_elapsed_ratio * 100.0)), 1)
        progress_gap = round(max(-50.0, min(100.0, expected_progress - actual_progress)), 1)

        # Materials
        material_delay_days = int(task_data.get("material_delay_days", 0))

        # Workers
        req_workers = max(1, int(task_data.get("required_workers", 5)))
        alloc_workers = int(task_data.get("allocated_workers", req_workers))
        worker_ratio = round(max(0.1, min(2.0, alloc_workers / req_workers)), 2)

        # Predecessors
        predecessor_delay_days = int(task_data.get("predecessor_delay_days", 0))

        # Weather
        weather_delay_hours = float(task_data.get("weather_delay_hours", 0.0))

        # Complexity
        task_complexity = int(task_data.get("task_complexity", 3))
        is_critical_path = 1 if task_data.get("is_critical_path") else 0

        # Cost variance
        planned_cost = float(task_data.get("planned_cost", 10000.0))
        actual_cost = float(task_data.get("actual_cost", planned_cost))
        cost_variance_ratio = round(max(0.5, min(2.5, actual_cost / max(1.0, planned_cost))), 2)

        return {
            "planned_duration_days": planned_duration,
            "days_elapsed_ratio": days_elapsed_ratio,
            "expected_progress": expected_progress,
            "actual_progress": actual_progress,
            "progress_gap": progress_gap,
            "material_delay_days": material_delay_days,
            "worker_availability_ratio": worker_ratio,
            "predecessor_delay_days": predecessor_delay_days,
            "weather_delay_hours": weather_delay_hours,
            "task_complexity": task_complexity,
            "is_critical_path": is_critical_path,
            "cost_variance_ratio": cost_variance_ratio
        }

    def assess_risk(self, task_data: dict) -> dict:
        """
        Runs ML prediction + Rule safety net + Explainability + Actionable recommendations.
        """
        feats = self.compute_features(task_data)
        
        # Rule baseline assessment
        rule_risk = "Low"
        if feats["days_elapsed_ratio"] > 1.0 and feats["actual_progress"] < 85.0:
            rule_risk = "High"
        elif feats["progress_gap"] > 25.0 or feats["material_delay_days"] > 5:
            rule_risk = "High"
        elif feats["progress_gap"] > 12.0 or feats["material_delay_days"] > 2 or feats["days_elapsed_ratio"] > 0.85:
            rule_risk = "Medium"

        # ML inference
        if self.model:
            feat_df = pd.DataFrame([feats])[FEATURE_COLUMNS]
            probs = self.model.predict_proba(feat_df)[0]
            # probs order: [0: Low, 1: Medium, 2: High]
            p_low = float(probs[0])
            p_med = float(probs[1]) if len(probs) > 1 else 0.0
            p_high = float(probs[2]) if len(probs) > 2 else 0.0

            # Composite continuous risk score (0 to 100)
            risk_score = round(p_med * 45.0 + p_high * 100.0, 1)

            if p_high >= 0.45 or risk_score >= 65.0:
                ml_risk = "High"
            elif p_med >= 0.40 or risk_score >= 35.0:
                ml_risk = "Medium"
            else:
                ml_risk = "Low"
        else:
            # Fallback if model not loaded
            risk_score = 75.0 if rule_risk == "High" else (40.0 if rule_risk == "Medium" else 15.0)
            ml_risk = rule_risk
            p_high = 0.8 if rule_risk == "High" else 0.1
            p_med = 0.7 if rule_risk == "Medium" else 0.2
            p_low = 0.8 if rule_risk == "Low" else 0.1

        # Hybrid Safety Net (Rule-based safety net for critical edge cases)
        final_risk = ml_risk
        safety_net_triggered = False
        if rule_risk == "High" and ml_risk == "Low":
            final_risk = "Medium"
            safety_net_triggered = True
            risk_score = max(risk_score, 50.0)

        # Estimate expected delay days
        predicted_delay_days = round(max(0.0, (risk_score / 100.0) * 12.0 * (1.0 + (feats["material_delay_days"] * 0.1))), 1)

        # Factor Attribution / Explainability
        key_factors = []
        if feats["progress_gap"] > 15.0:
            key_factors.append({
                "factor": "Schedule Deficit",
                "severity": "High" if feats["progress_gap"] > 25.0 else "Medium",
                "detail": f"Actual progress ({feats['actual_progress']}%) lags behind expected ({feats['expected_progress']}%) by {feats['progress_gap']}%."
            })
        elif feats["progress_gap"] < -5.0:
            key_factors.append({
                "factor": "Schedule Lead",
                "severity": "Positive",
                "detail": f"Task is progressing {abs(feats['progress_gap'])}% ahead of schedule."
            })

        if feats["material_delay_days"] > 0:
            key_factors.append({
                "factor": "Material Supply Chain Delay",
                "severity": "High" if feats["material_delay_days"] >= 3 else "Medium",
                "detail": f"Required material delivery is delayed by {feats['material_delay_days']} days."
            })

        if feats["worker_availability_ratio"] < 0.85:
            pct_short = int((1.0 - feats["worker_availability_ratio"]) * 100)
            key_factors.append({
                "factor": "Manpower Shortage",
                "severity": "High" if feats["worker_availability_ratio"] < 0.7 else "Medium",
                "detail": f"Assigned site manpower is {pct_short}% below the required staffing level."
            })

        if feats["predecessor_delay_days"] > 0:
            key_factors.append({
                "factor": "Upstream Dependency Lag",
                "severity": "Medium",
                "detail": f"Predecessor task delays propagated {feats['predecessor_delay_days']} days into this activity."
            })

        if feats["cost_variance_ratio"] > 1.15:
            overrun = int((feats["cost_variance_ratio"] - 1.0) * 100)
            key_factors.append({
                "factor": "Budget Overrun",
                "severity": "Medium",
                "detail": f"Cost incurred is running {overrun}% above planned budget allocation."
            })

        if not key_factors:
            key_factors.append({
                "factor": "Normal Progress",
                "severity": "Low",
                "detail": "Task schedule, workforce, and material deliveries are operating within target tolerance."
            })

        # Actionable Recommendations
        recommended_actions = []
        if feats["material_delay_days"] > 0:
            recommended_actions.append(
                f"Contact supplier to expedite shipment or engage local secondary distributor to source critical materials within 24-48 hours."
            )
        if feats["worker_availability_ratio"] < 0.85:
            recommended_actions.append(
                f"Reallocate 3-5 workers from non-critical floating tasks or approve temporary subcontractor labor to restore planned crew size."
            )
        if feats["progress_gap"] > 20.0:
            recommended_actions.append(
                f"Authorize an accelerated shift / weekend overtime and adjust the next milestone date review with project stakeholders."
            )
        if feats["is_critical_path"] and final_risk in ["Medium", "High"]:
            recommended_actions.append(
                f"PRIORITY ACTION: This task is on the Critical Path. Fast-track approval of resource requests to avoid extending project handover date."
            )
        if not recommended_actions:
            recommended_actions.append("Continue standard daily progress logging and monitor upcoming material dispatch dates.")

        # Human-readable summary synthesis (as in presentation guide page 3 & 9)
        task_title = task_data.get("title", "Selected Task")
        primary_reason = key_factors[0]["detail"] if key_factors else "operating within normal limits"
        first_action = recommended_actions[0] if recommended_actions else "Monitor daily."

        executive_summary = (
            f"'{task_title}' is assessed as {final_risk} Risk (Score: {risk_score}/100). "
            f"Key reason: {primary_reason} "
            f"Suggested action: {first_action}"
        )

        return {
            "risk_level": final_risk,
            "risk_score": risk_score,
            "rule_risk_level": rule_risk,
            "delay_probability": round(p_high * 100.0, 1),
            "predicted_delay_days": predicted_delay_days,
            "safety_net_triggered": safety_net_triggered,
            "key_factors": key_factors,
            "recommended_actions": recommended_actions,
            "executive_summary": executive_summary,
            "features_used": feats
        }

risk_engine = ConstructionRiskEngine()
