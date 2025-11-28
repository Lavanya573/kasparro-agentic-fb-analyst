from __future__ import annotations

from pathlib import Path
from typing import Dict, List


class PlannerAgent:
    def __init__(self, prompt_path: str) -> None:
        self.prompt = Path(prompt_path).read_text(encoding="utf-8")

    def create_plan(self, query: str) -> Dict[str, List[Dict[str, str]]]:
        tasks = [
            {
                "id": "task_data_load",
                "owner": "Data",
                "objective": "Load dataset, validate schema, highlight ROAS/CTR trends",
                "inputs": ["config.paths.data_sample"],
                "expected_output": "JSON summary with trend_highlights, low_ctr_entities",
            },
            {
                "id": "task_insights",
                "owner": "Insight",
                "objective": "Generate hypotheses explaining ROAS fluctuation",
                "inputs": ["task_data_load"],
                "expected_output": "List of hypotheses with metrics",
            },
            {
                "id": "task_evaluate",
                "owner": "Evaluator",
                "objective": "Quantitatively score each hypothesis and assign confidence",
                "inputs": ["task_insights", "task_data_load"],
                "expected_output": "Evaluation array with verdict + confidence",
            },
            {
                "id": "task_creatives",
                "owner": "Creative",
                "objective": "Propose new creative directions for low CTR campaigns",
                "inputs": ["task_data_load"],
                "expected_output": "Campaign-level creative ideas covering multiple angles",
            },
        ]

        return {
            "intent": query.strip(),
            "tasks": tasks,
        }