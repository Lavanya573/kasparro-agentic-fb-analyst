from __future__ import annotations

import argparse
from src.orchestrator import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Kasparro Agentic Facebook Analyst")
    parser.add_argument("query", nargs="?", default="Analyze ROAS drop", help="Marketer request to analyze")
    args = parser.parse_args()
    result = run_pipeline(args.query)
    insights_path = result.get("insights", {}).get("generated_at", "")
    print("Run complete. Insights written to reports/insights.json and creatives.json.")
    print(f"Report ready at {result.get('report_path')}")
    if insights_path:
        print(f"Timestamp: {insights_path}")


if __name__ == "__main__":
    main()