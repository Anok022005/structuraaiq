import json
from datetime import datetime, timedelta
from typing import List, Dict, Any


class WhatIfSimulator:
    """
    Simulates perturbation effects (task delays, material stockouts, workforce cuts)
    across construction task dependency networks (DAG / CPM).
    """

    @staticmethod
    def simulate_delay(
        tasks: List[Dict[str, Any]],
        target_task_id: int,
        added_delay_days: int,
        daily_overhead_rate: float = 0.0,
    ) -> Dict[str, Any]:
        task_map = {t["id"]: dict(t) for t in tasks}
        if target_task_id not in task_map:
            return {"error": f"Task {target_task_id} not found"}

        children_map = {t["id"]: [] for t in tasks}
        for t in tasks:
            deps = t.get("dependency_ids") or []
            if isinstance(deps, str):
                try:
                    deps = json.loads(deps)
                except Exception:
                    deps = []
            for dep_id in deps:
                if dep_id in children_map:
                    children_map[dep_id].append(t["id"])

        delays = {t["id"]: 0 for t in tasks}
        delays[target_task_id] = added_delay_days

        queue = [target_task_id]
        visited = set()
        impacted_task_ids = []

        while queue:
            current_id = queue.pop(0)
            current_delay = delays[current_id]

            for child_id in children_map.get(current_id, []):
                new_child_delay = max(delays[child_id], current_delay)
                delays[child_id] = new_child_delay
                if child_id not in visited:
                    visited.add(child_id)
                    queue.append(child_id)
                    impacted_task_ids.append(child_id)

        impact_details = []
        original_max_end = None
        simulated_max_end = None

        for t in tasks:
            tid = t["id"]
            p_end_str = t.get("planned_end")
            try:
                p_end = datetime.strptime(str(p_end_str)[:10], "%Y-%m-%d").date()
            except Exception:
                p_end = datetime.now().date()

            if original_max_end is None or p_end > original_max_end:
                original_max_end = p_end

            delay_days = delays[tid]
            new_end = p_end + timedelta(days=delay_days)

            if simulated_max_end is None or new_end > simulated_max_end:
                simulated_max_end = new_end

            if tid == target_task_id or tid in impacted_task_ids:
                impact_details.append(
                    {
                        "task_id": tid,
                        "title": t.get("title", f"Task #{tid}"),
                        "original_end": str(p_end),
                        "simulated_end": str(new_end),
                        "days_delayed": delay_days,
                        "is_initiator": (tid == target_task_id),
                        "is_milestone": bool(t.get("is_milestone")),
                        "is_critical_path": bool(t.get("is_critical_path")),
                    }
                )

        overall_project_delay = (
            max(0, (simulated_max_end - original_max_end).days)
            if (original_max_end and simulated_max_end)
            else added_delay_days
        )
        estimated_cost_impact = round(overall_project_delay * max(0.0, float(daily_overhead_rate)), 2)

        return {
            "target_task_id": target_task_id,
            "target_task_title": task_map[target_task_id].get("title"),
            "input_delay_days": added_delay_days,
            "impacted_tasks_count": len(impact_details),
            "overall_project_delay_days": overall_project_delay,
            "original_project_completion": str(original_max_end),
            "simulated_project_completion": str(simulated_max_end),
            "daily_overhead_rate": round(float(daily_overhead_rate), 2),
            "estimated_cost_impact": estimated_cost_impact,
            "impacted_tasks": impact_details,
        }
