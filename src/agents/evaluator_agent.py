from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from .data_agent import DataContext


class EvaluatorAgent:
    def __init__(self, config: Dict[str, Any], prompt_path: str) -> None:
        self.config = config
        self.analysis_cfg = config.get("analysis", {})
        self.prompt = Path(prompt_path).read_text(encoding="utf-8")
        self.min_confidence = float(self.analysis_cfg.get("min_confidence", 0.35))

    def evaluate(self, hypotheses: List[Dict[str, Any]], context: DataContext) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        for hypothesis in hypotheses:
            driver = hypothesis.get("driver")
            if driver == "audience_fatigue":
                result = self._eval_audience_fatigue(hypothesis, context)
            elif driver == "creative_underperformance":
                result = self._eval_creative_underperf(hypothesis, context)
            elif driver == "spend_shift":
                result = self._eval_spend_shift(hypothesis, context)
            else:
                result = self._eval_generic(hypothesis, context)
            results.append(result)
        return results

    # ------------------------------------------------------------------
    def _eval_audience_fatigue(self, hypothesis: Dict[str, Any], context: DataContext) -> Dict[str, Any]:
        cohort = hypothesis.get("target", {}).get("value")
        stats = self._find_record(context.aggregates.get("audience_window", []), cohort)
        if not stats:
            return self._fallback_result(hypothesis, "Audience cohort data unavailable.")
        ctr_recent = stats.get("ctr_recent", 0.0)
        ctr_prior = stats.get("ctr_prior", 0.0)
        drop_ratio = (ctr_prior - ctr_recent) / max(ctr_prior, 1e-6)
        spend_recent = stats.get("spend_recent", 0.0)
        tests = [
            {"metric": "ctr_drop_ratio", "value": round(drop_ratio, 3)},
            {"metric": "spend_recent", "value": round(spend_recent, 2)},
        ]
        confidence = min(0.95, max(self.min_confidence, drop_ratio))
        verdict = "supported" if drop_ratio >= self.analysis_cfg.get("fatigue_ctr_drop", 0.15) else "inconclusive"
        notes = "Strong CTR decline with active spend." if verdict == "supported" else "Drop below fatigue threshold; monitor." 
        return self._result(hypothesis, tests, confidence, verdict, notes)

    def _eval_creative_underperf(self, hypothesis: Dict[str, Any], context: DataContext) -> Dict[str, Any]:
        creative_type = hypothesis.get("target", {}).get("value")
        stats = self._find_record(context.aggregates.get("creative_window", []), creative_type)
        if not stats:
            return self._fallback_result(hypothesis, "Creative cohort data unavailable.")
        delta = stats.get("roas_prior", 0.0) - stats.get("roas_recent", 0.0)
        tests = [
            {"metric": "roas_recent", "value": round(stats.get("roas_recent", 0.0), 3)},
            {"metric": "roas_delta", "value": round(delta, 3)},
        ]
        confidence = min(0.9, max(self.min_confidence, delta))
        verdict = "supported" if delta >= self.analysis_cfg.get("creative_underperf_delta", 0.1) else "inconclusive"
        notes = "Recent ROAS materially lower than prior." if verdict == "supported" else "ROAS gap below configured delta."
        return self._result(hypothesis, tests, confidence, verdict, notes)

    def _eval_spend_shift(self, hypothesis: Dict[str, Any], context: DataContext) -> Dict[str, Any]:
        campaign = hypothesis.get("target", {}).get("value")
        stats = self._find_record(context.aggregates.get("campaign_window", []), campaign)
        overall_roas = context.aggregates.get("window", {}).get("window_metrics", {}).get("recent", {}).get("roas", 0.0)
        if not stats:
            return self._fallback_result(hypothesis, "Campaign record missing in current window.")
        gap = overall_roas - stats.get("roas_recent", 0.0)
        spend_recent = stats.get("spend_recent", 0.0)
        tests = [
            {"metric": "roas_gap_to_portfolio", "value": round(gap, 3)},
            {"metric": "campaign_spend_recent", "value": round(spend_recent, 2)},
        ]
        spend_weight = min(0.5, spend_recent / max(self.analysis_cfg.get("min_spend_focus", 1000), 1))
        confidence = min(0.95, max(self.min_confidence, gap + spend_weight * 0.1))
        verdict = "supported" if gap > 0 and spend_recent >= self.analysis_cfg.get("min_spend_focus", 1000) else "inconclusive"
        notes = "Campaign scaling despite lagging ROAS." if verdict == "supported" else "Gap or spend below threshold."
        return self._result(hypothesis, tests, confidence, verdict, notes)

    def _eval_generic(self, hypothesis: Dict[str, Any], context: DataContext) -> Dict[str, Any]:
        window = context.aggregates.get("window", {}).get("window_metrics", {})
        tests = [
            {"metric": "portfolio_roas_recent", "value": round(window.get("recent", {}).get("roas", 0.0), 3)},
            {"metric": "portfolio_roas_delta", "value": round(window.get("delta", {}).get("roas", 0.0), 3)},
        ]
        return self._result(hypothesis, tests, self.min_confidence, "inconclusive", "Generic hypothesis requires more data.")

    # ------------------------------------------------------------------
    def _find_record(self, records: List[Dict[str, Any]], key: str | None) -> Dict[str, Any] | None:
        for record in records:
            if record.get("group") == key:
                return record
        return None

    def _result(
        self,
        hypothesis: Dict[str, Any],
        tests: List[Dict[str, float]],
        confidence: float,
        verdict: str,
        notes: str,
    ) -> Dict[str, Any]:
        payload = {
            "hypothesis_id": hypothesis.get("id"),
            "tests": tests,
            "confidence": round(float(confidence), 3),
            "verdict": verdict,
            "notes": notes,
        }
        if payload["confidence"] < self.min_confidence:
            payload["retry_recommendation"] = "Collect additional cohorts or extend date range."
        return payload

    def _fallback_result(self, hypothesis: Dict[str, Any], note: str) -> Dict[str, Any]:
        return self._result(
            hypothesis,
            tests=[],
            confidence=self.min_confidence,
            verdict="insufficient_data",
            notes=note,
        )