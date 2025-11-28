from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from .data_agent import DataContext


class InsightAgent:
    def __init__(self, config: Dict[str, Any], prompt_path: str) -> None:
        self.config = config
        self.analysis_cfg = config.get("analysis", {})
        self.prompt = Path(prompt_path).read_text(encoding="utf-8")

    def generate(self, plan: Dict[str, Any], context: DataContext) -> List[Dict[str, Any]]:
        _ = plan  # The deterministic version does not branch on the plan yet.
        hypotheses: List[Dict[str, Any]] = []
        window = context.aggregates.get("window", {})
        audience_window = context.aggregates.get("audience_window", [])
        creative_window = context.aggregates.get("creative_window", [])
        campaign_window = context.aggregates.get("campaign_window", [])

        fatigue_hypothesis = self._audience_fatigue_hypothesis(audience_window)
        if fatigue_hypothesis:
            hypotheses.append(fatigue_hypothesis)

        creative_hypothesis = self._creative_underperf_hypothesis(creative_window)
        if creative_hypothesis:
            hypotheses.append(creative_hypothesis)

        spend_shift = self._spend_shift_hypothesis(campaign_window, window)
        if spend_shift:
            hypotheses.append(spend_shift)

        if not hypotheses:
            hypotheses.append(
                {
                    "id": "H_fallback",
                    "statement": "ROAS movement is primarily driven by overall spend mix volatility.",
                    "driver": "spend_volatility",
                    "target": {"type": "portfolio", "value": "all"},
                    "supporting_metrics": window.get("window_metrics", {}),
                    "assumptions": ["Requires deeper cohort splits to isolate driver."],
                }
            )
        return hypotheses

    # ------------------------------------------------------------------
    def _audience_fatigue_hypothesis(self, audience_window: List[Dict[str, Any]]) -> Dict[str, Any] | None:
        if not audience_window:
            return None
        fatigue_threshold = self.analysis_cfg.get("fatigue_ctr_drop", 0.15)
        candidates = []
        for record in audience_window:
            ctr_recent = record.get("ctr_recent", 0.0)
            ctr_prior = record.get("ctr_prior", 0.0)
            spend_recent = record.get("spend_recent", 0.0)
            if ctr_prior <= 0:
                continue
            drop_ratio = (ctr_prior - ctr_recent) / max(ctr_prior, 1e-6)
            if drop_ratio >= fatigue_threshold:
                candidates.append((drop_ratio, spend_recent, record))
        if not candidates:
            return None
        candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
        drop_ratio, spend_recent, record = candidates[0]
        return {
            "id": "H1",
            "statement": f"Audience fatigue detected for {record['group']} with CTR dropping {drop_ratio:.0%} while still spending ${spend_recent:,.0f}.",
            "driver": "audience_fatigue",
            "target": {"type": "audience_type", "value": record["group"]},
            "supporting_metrics": {
                "ctr_recent": round(float(record.get("ctr_recent", 0.0)), 4),
                "ctr_prior": round(float(record.get("ctr_prior", 0.0)), 4),
                "spend_recent": round(float(spend_recent), 2),
            },
            "assumptions": ["Creative rotation cadence unchanged during window."],
        }

    def _creative_underperf_hypothesis(self, creative_window: List[Dict[str, Any]]) -> Dict[str, Any] | None:
        if not creative_window:
            return None
        min_delta = self.analysis_cfg.get("creative_underperf_delta", 0.1)
        underperf = []
        for record in creative_window:
            roas_recent = record.get("roas_recent", 0.0)
            roas_prior = record.get("roas_prior", 0.0)
            delta = roas_prior - roas_recent
            if delta >= min_delta and roas_prior > 0:
                underperf.append((delta, record))
        if not underperf:
            return None
        underperf.sort(key=lambda x: x[0], reverse=True)
        delta, record = underperf[0]
        return {
            "id": "H2",
            "statement": f"{record['group']} creatives lost {delta:.2f} ROAS vs the previous period, indicating message exhaustion.",
            "driver": "creative_underperformance",
            "target": {"type": "creative_type", "value": record["group"]},
            "supporting_metrics": {
                "roas_recent": round(float(record.get("roas_recent", 0.0)), 3),
                "roas_prior": round(float(record.get("roas_prior", 0.0)), 3),
                "spend_recent": round(float(record.get("spend_recent", 0.0)), 2),
            },
            "assumptions": ["Media budget distribution remained comparable."],
        }

    def _spend_shift_hypothesis(self, campaign_window: List[Dict[str, Any]], window: Dict[str, Any]) -> Dict[str, Any] | None:
        if not campaign_window:
            return None
        min_spend = self.analysis_cfg.get("min_spend_focus", 1000)
        overall_recent_roas = window.get("window_metrics", {}).get("recent", {}).get("roas", 0.0)
        laggard = []
        for record in campaign_window:
            spend_recent = record.get("spend_recent", 0.0)
            if spend_recent < min_spend:
                continue
            roas_recent = record.get("roas_recent", 0.0)
            if roas_recent < overall_recent_roas:
                laggard.append((overall_recent_roas - roas_recent, record))
        if not laggard:
            return None
        laggard.sort(key=lambda x: x[0], reverse=True)
        gap, record = laggard[0]
        return {
            "id": "H3",
            "statement": f"Spend concentrated in {record['group']} where ROAS trails the portfolio by {gap:.2f} points.",
            "driver": "spend_shift",
            "target": {"type": "campaign_name", "value": record["group"]},
            "supporting_metrics": {
                "campaign_roas": round(float(record.get("roas_recent", 0.0)), 3),
                "portfolio_roas": round(float(overall_recent_roas), 3),
                "spend_recent": round(float(record.get("spend_recent", 0.0)), 2),
            },
            "assumptions": ["Campaign objective unchanged across windows."],
        }