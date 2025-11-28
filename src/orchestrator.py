from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .agents.planner import PlannerAgent
from .agents.data_agent import DataAgent, DataContext
from .agents.insight_agent import InsightAgent
from .agents.evaluator_agent import EvaluatorAgent
from .agents.creative_agent import CreativeAgent
from .utils.config import load_config, save_json, save_text
from .utils.logger import RunLogger


class AgenticFacebookAnalyst:
    def __init__(self, config: Dict[str, Any]) -> None:
        self.config = config
        self.paths = config.get("paths", {})
        self.logger = RunLogger()
        self.planner = PlannerAgent("prompts/planner.md")
        self.data_agent = DataAgent(config, "prompts/data_agent.md")
        self.insight_agent = InsightAgent(config, "prompts/insight_agent.md")
        self.evaluator_agent = EvaluatorAgent(config, "prompts/evaluator_agent.md")
        self.creative_agent = CreativeAgent(config, "prompts/creative_agent.md")

    def run(self, query: str) -> Dict[str, Any]:
        plan = self.planner.create_plan(query)
        self.logger.log("planner.plan", plan)

        context = self.data_agent.process()
        self.logger.log("data.summary", {k: context.summary[k] for k in ("overall_stats", "trend_highlights", "window_comparison")})

        hypotheses = self.insight_agent.generate(plan, context)
        self.logger.log("insight.hypotheses", {"count": len(hypotheses)})

        evaluations = self.evaluator_agent.evaluate(hypotheses, context)
        self.logger.log("evaluator.results", {"verdicts": [ev.get("verdict") for ev in evaluations]})

        creative_recs = self.creative_agent.generate(context)
        self.logger.log("creative.recommendations", {"campaigns": len(creative_recs)})

        timestamp = datetime.utcnow().isoformat() + "Z"
        insights_payload = self._build_insights_payload(query, timestamp, hypotheses, evaluations)
        creatives_payload = self._build_creatives_payload(timestamp, creative_recs, context)
        report_md = self._build_report(query, timestamp, context, insights_payload, creatives_payload)

        save_json(insights_payload, self.paths.get("insights", "reports/insights.json"))
        save_json(creatives_payload, self.paths.get("creatives", "reports/creatives.json"))
        save_text(report_md, self.paths.get("report", "reports/report.md"))

        log_path = Path(self.paths.get("logs_dir", "logs")) / f"run_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        self.logger.dump(log_path)

        return {
            "insights": insights_payload,
            "creatives": creatives_payload,
            "report_path": self.paths.get("report"),
        }

    # ------------------------------------------------------------------
    def _build_insights_payload(
        self,
        query: str,
        timestamp: str,
        hypotheses: List[Dict[str, Any]],
        evaluations: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        eval_map = {item["hypothesis_id"]: item for item in evaluations}
        combined = []
        for hypothesis in hypotheses:
            combined.append(
                {
                    **hypothesis,
                    "evaluation": eval_map.get(hypothesis.get("id"), {}),
                }
            )
        return {
            "query": query,
            "generated_at": timestamp,
            "insights": combined,
        }

    def _build_creatives_payload(
        self,
        timestamp: str,
        creative_recs: List[Dict[str, Any]],
        context: DataContext,
    ) -> Dict[str, Any]:
        return {
            "generated_at": timestamp,
            "threshold": context.aggregates.get("low_ctr_threshold"),
            "campaigns": creative_recs,
        }

    def _build_report(
        self,
        query: str,
        timestamp: str,
        context: DataContext,
        insights: Dict[str, Any],
        creatives: Dict[str, Any],
    ) -> str:
        overall = context.summary.get("overall_stats", {})
        window = context.summary.get("window_comparison", {})
        lines = [
            "# Agentic Facebook Performance Review",
            f"_Generated at {timestamp}_",
            "",
            "## Marketer Question",
            f"{query}",
            "",
            "## Portfolio Snapshot",
            f"- Spend: ${overall.get('spend', 0):,.0f}",
            f"- Revenue: ${overall.get('revenue', 0):,.0f}",
            f"- ROAS: {overall.get('roas', 0):.2f}",
            f"- CTR: {overall.get('ctr', 0)*100:.2f}%",
            "",
            "## Recent vs Prior Window",
            f"- ROAS Δ: {window.get('delta', {}).get('roas', 0):.2f}",
            f"- CTR Δ: {window.get('delta', {}).get('ctr', 0)*100:.2f} bps",
            "",
            "## Diagnosed Drivers",
        ]
        for insight in insights.get("insights", []):
            evaluation = insight.get("evaluation", {})
            lines.append(
                f"- **{insight.get('statement')}** (Verdict: {evaluation.get('verdict', 'n/a')}, Confidence: {evaluation.get('confidence', 0):.2f})"
            )
        lines.extend([
            "",
            "## Creative Recommendations",
        ])
        for campaign in creatives.get("campaigns", []):
            lines.append(f"- {campaign['campaign']}: {campaign['reason']}")
            for idea in campaign.get("ideas", []):
                lines.append(f"  - {idea['angle']}: {idea['headline']} / {idea['cta']}")
        lines.extend([
            "",
            "## Next Actions",
            "- Rotate fatigued audiences into fresh lookalike or prospecting pools.",
            "- Test new creative angles supplied above against lagging campaigns.",
            "- Rebalance spend away from underperforming campaigns until ROAS stabilizes.",
        ])
        return "\n".join(lines)


def run_pipeline(query: str) -> Dict[str, Any]:
    config = load_config()
    analyst = AgenticFacebookAnalyst(config)
    return analyst.run(query)