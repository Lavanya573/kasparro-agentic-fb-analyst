import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from src.agents.data_agent import DataContext
from src.agents.evaluator_agent import EvaluatorAgent


def test_audience_fatigue_supported():
    config = {
        "analysis": {
            "min_confidence": 0.35,
            "fatigue_ctr_drop": 0.15,
            "creative_underperf_delta": 0.1,
            "min_spend_focus": 500,
        }
    }
    evaluator = EvaluatorAgent(config, "prompts/evaluator_agent.md")
    context = DataContext(
        rows=[],
        summary={},
        aggregates={
            "audience_window": [
                {
                    "group": "Retargeting",
                    "ctr_recent": 0.01,
                    "ctr_prior": 0.02,
                    "spend_recent": 2000,
                }
            ],
        },
    )
    hypothesis = {
        "id": "H1",
        "driver": "audience_fatigue",
        "target": {"value": "Retargeting"},
    }
    result = evaluator.evaluate([hypothesis], context)[0]
    assert result["verdict"] == "supported"
    assert result["confidence"] >= 0.35