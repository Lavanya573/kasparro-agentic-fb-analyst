# Kasparro Agentic FB Analyst

Self-directed multi-agent workflow that diagnoses Facebook Ads ROAS volatility, validates hypotheses, and proposes refreshed creative directions.

## Quick Start
1. **Install deps**
   `ash
   python -m venv .venv && .venv\Scripts\activate
   pip install -r requirements.txt
   `
2. **Run analysis**
   `ash
   python run.py "Analyze ROAS drop"
   `
3. **Inspect outputs** in eports/ (Markdown + JSON) and run logs in logs/.

## Data Instructions
- Default sample dataset lives at data/synthetic_fb_ads_undergarments.csv.
- Configure a larger file via config/config.yaml (paths.data_full). Switch between sample/full by toggling data_mode.
- data/README.md documents schema expectations.

## Repo Layout
`
├── config/config.yaml         # thresholds, paths, seeds
├── data/                      # sample dataset + docs
├── prompts/                   # structured prompts per agent
├── src/agents/                # planner, data, insight, evaluator, creative
├── src/orchestrator.py        # AgenticFacebookAnalyst runtime
├── reports/                   # report.md, insights.json, creatives.json
├── logs/                      # structured run logs
├── tests/                     # pytest smoke tests
└── agent_graph.md             # planner→evaluator diagram
`

## Agentic Architecture
See gent_graph.md for the full mermaid diagram. High-level loop:
1. **Planner** parses the marketer query into ordered tasks.
2. **Data Agent** enforces schema, builds rolling-window deltas, surfaces low-CTR cohorts.
3. **Insight Agent** converts signals into hypotheses (audience fatigue, creative drag, spend shifts).
4. **Evaluator** quantifies each hypothesis, attaching confidence + retry guidance.
5. **Creative Generator** reuses high-performing copy themes to craft new angles for lagging campaigns.
6. **Report Composer** merges everything into Markdown, JSON, and observable logs.

## Validation Layer
The Evaluator Agent (see src/agents/evaluator_agent.py) applies deterministic heuristics:
- Audience fatigue requires CTR drop ≥ configured percentage while maintaining spend.
- Creative underperformance requires ROAS decline ≥ delta threshold.
- Spend shift tests campaign ROAS vs portfolio and enforces minimum spend.
Each evaluation returns erdict, confidence, and test metrics; low-confidence items get retry recommendations.

## Example Outputs
After running python run.py "Diagnose ROAS swing" you will find:
- eports/insights.json → hypotheses + evaluations.
- eports/creatives.json → campaign-level creative refresh plan.
- eports/report.md → marketer-ready summary referencing quantitative evidence and creative next steps.

## Testing & Tooling
- make test (or pytest) runs evaluator smoke tests.
- make lint performs a lightweight syntax check via python -m compileall src.
- Modify thresholds, paths, or idea styles via config/config.yaml.