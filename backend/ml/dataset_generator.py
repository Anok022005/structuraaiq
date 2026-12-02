import numpy as np
import pandas as pd
import json
from pathlib import Path

def generate_construction_dataset(n_samples: int = 1600, random_state: int = 42) -> pd.DataFrame:
    """
    Generates a realistic synthetic historical dataset of construction tasks
    derived from empirical civil engineering project management patterns.
    """
    np.random.seed(random_state)

    # 1. Planned Duration (days)
    planned_duration = np.random.choice([5, 7, 10, 14, 20, 30, 45, 60], size=n_samples, p=[0.1, 0.15, 0.2, 0.2, 0.15, 0.1, 0.05, 0.05])

    # 2. Project Execution Stage (how far into planned duration: 0.1 to 1.1)
    days_elapsed_ratio = np.random.uniform(0.1, 1.1, size=n_samples)
    days_elapsed = np.round(planned_duration * days_elapsed_ratio)

    # 3. Expected progress at this point (assuming S-curve with slight noise)
    # Using smooth sigmoid-like progression for expected progress
    expected_progress = np.clip(days_elapsed_ratio * 100.0, 0.0, 100.0)

    # 4. Resource & Material Constraints
    # Material delay days: 0 for 65% tasks, 1-12 days for others
    has_mat_delay = np.random.binomial(1, 0.35, size=n_samples)
    material_delay_days = has_mat_delay * np.random.exponential(scale=3.5, size=n_samples).astype(int)
    material_delay_days = np.clip(material_delay_days, 0, 15)

    # Worker availability ratio (allocated / required): normally 1.0, sometimes shortage (0.4 - 0.9)
    worker_ratio = np.random.normal(loc=0.92, scale=0.18, size=n_samples)
    worker_ratio = np.clip(worker_ratio, 0.40, 1.25)

    # Predecessor delay propagation
    predecessor_delayed = np.random.binomial(1, 0.28, size=n_samples)
    predecessor_delay_days = predecessor_delayed * np.random.randint(1, 9, size=n_samples)

    # Weather impact (hours of delay)
    weather_delay_hours = np.random.choice([0, 4, 8, 16, 24], size=n_samples, p=[0.6, 0.18, 0.12, 0.07, 0.03])

    # Complexity (1=low finish, 5=heavy foundation/concrete)
    task_complexity = np.random.choice([1, 2, 3, 4, 5], size=n_samples, p=[0.15, 0.25, 0.3, 0.2, 0.1])

    # Critical path flag
    is_critical_path = np.random.binomial(1, 0.35, size=n_samples)

    # 5. Realistic Actual Progress generation influenced by the obstacles
    # Performance deficit factor
    friction = (
        (1.0 - worker_ratio) * 35.0 +
        (material_delay_days * 3.0) +
        (predecessor_delay_days * 2.5) +
        (weather_delay_hours / 8.0 * 2.0) +
        (task_complexity - 2.5) * 4.0 +
        np.random.normal(0, 7.0, size=n_samples)
    )
    
    actual_progress = expected_progress - np.maximum(0, friction * (days_elapsed_ratio ** 0.8))
    actual_progress = np.clip(actual_progress, 0.0, 100.0)
    actual_progress = np.round(actual_progress, 1)

    progress_gap = np.round(expected_progress - actual_progress, 1)

    # Cost variance ratio (actual / planned)
    cost_variance_ratio = 1.0 + (progress_gap / 100.0) * 0.4 + (material_delay_days * 0.02) + np.random.normal(0, 0.05, size=n_samples)
    cost_variance_ratio = np.clip(np.round(cost_variance_ratio, 2), 0.85, 1.75)

    # 6. Compute Ground Truth final delay (days)
    # A task will face final delay if progress lag + material delay + predecessor delay + low workforce
    latent_delay_risk = (
        0.22 * progress_gap +
        0.75 * material_delay_days +
        0.65 * predecessor_delay_days +
        np.maximum(0, (1.0 - worker_ratio) * 12.0) +
        (weather_delay_hours / 8.0 * 1.5) +
        (task_complexity - 2) * 1.2 +
        np.random.normal(0, 1.2, size=n_samples)
    )
    
    actual_delay_days = np.maximum(0, np.round(latent_delay_risk)).astype(int)

    # Classify Delay Risk Category:
    # 0 = Low Risk (<= 2 days delay)
    # 1 = Medium Risk (3 to 6 days delay)
    # 2 = High Risk (>= 7 days delay)
    delay_risk_class = np.zeros(n_samples, dtype=int)
    delay_risk_class[(actual_delay_days >= 3) & (actual_delay_days <= 6)] = 1
    delay_risk_class[actual_delay_days >= 7] = 2

    # Baseline rule-based classification (for scientific comparison in research question)
    # Traditional rule: flags high risk ONLY IF already overdue (days_elapsed_ratio > 1.0 and progress < 85%)
    # or progress_gap > 25%. Misses early compound indicators (worker shortage + material lead time).
    rule_pred_class = np.zeros(n_samples, dtype=int)
    for i in range(n_samples):
        if days_elapsed_ratio[i] > 1.0 and actual_progress[i] < 85.0:
            rule_pred_class[i] = 2
        elif progress_gap[i] > 25.0 or material_delay_days[i] > 5:
            rule_pred_class[i] = 2
        elif progress_gap[i] > 12.0 or material_delay_days[i] > 2 or days_elapsed_ratio[i] > 0.85:
            rule_pred_class[i] = 1
        else:
            rule_pred_class[i] = 0

    df = pd.DataFrame({
        "planned_duration_days": planned_duration,
        "days_elapsed_ratio": np.round(days_elapsed_ratio, 2),
        "expected_progress": np.round(expected_progress, 1),
        "actual_progress": actual_progress,
        "progress_gap": progress_gap,
        "material_delay_days": material_delay_days,
        "worker_availability_ratio": np.round(worker_ratio, 2),
        "predecessor_delay_days": predecessor_delay_days,
        "weather_delay_hours": weather_delay_hours,
        "task_complexity": task_complexity,
        "is_critical_path": is_critical_path,
        "cost_variance_ratio": cost_variance_ratio,
        "actual_delay_days": actual_delay_days,
        "delay_risk_class": delay_risk_class, # Ground Truth: 0=Low, 1=Medium, 2=High
        "rule_pred_class": rule_pred_class     # Rule Baseline
    })

    return df

if __name__ == "__main__":
    df = generate_construction_dataset()
    print("Dataset generated with shape:", df.shape)
    print("Risk Class distribution:\n", df["delay_risk_class"].value_counts())
