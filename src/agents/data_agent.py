from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple


@dataclass
class DataContext:
    rows: List[Dict[str, Any]]
    summary: Dict[str, Any]
    aggregates: Dict[str, Any]


class DataAgent:
    REQUIRED_COLS = {
        "campaign_name",
        "adset_name",
        "date",
        "spend",
        "impressions",
        "clicks",
        "ctr",
        "purchases",
        "revenue",
        "roas",
        "creative_type",
        "creative_message",
        "audience_type",
        "platform",
        "country",
    }

    def __init__(self, config: Dict[str, Any], prompt_path: str) -> None:
        self.config = config
        self.analysis_cfg = config.get("analysis", {})
        self.paths = config.get("paths", {})
        self.prompt = Path(prompt_path).read_text(encoding="utf-8")

    def process(self) -> DataContext:
        rows, notes = self._load_dataset()
        summary, aggregates = self._summarize(rows, notes)
        return DataContext(rows=rows, summary=summary, aggregates=aggregates)

    # ------------------------------------------------------------------
    def _load_dataset(self) -> Tuple[List[Dict[str, Any]], List[str]]:
        mode = self.config.get("data_mode", "sample")
        data_path = self.paths.get("data_full") if mode == "full" else self.paths.get("data_sample")
        if not data_path:
            raise ValueError("Data path not configured")
        csv_path = Path(data_path)
        if not csv_path.exists():
            raise FileNotFoundError(f"Dataset not found at {csv_path}")

        notes: List[str] = []
        rows: List[Dict[str, Any]] = []
        with csv_path.open("r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            missing_cols = self.REQUIRED_COLS.difference(reader.fieldnames or [])
            if missing_cols:
                notes.append(f"Missing columns: {sorted(missing_cols)}")
            for raw in reader:
                row = self._normalize_row(raw)
                rows.append(row)
        rows.sort(key=lambda r: r["date"])
        return rows, notes

    def _normalize_row(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        row = dict(raw)
        row["date"] = self._parse_date(row.get("date"))
        row["spend"] = float(row.get("spend", 0) or 0)
        row["revenue"] = float(row.get("revenue", 0) or 0)
        row["impressions"] = float(row.get("impressions", 0) or 0)
        row["clicks"] = float(row.get("clicks", 0) or 0)
        row["purchases"] = float(row.get("purchases", 0) or 0)
        ctr_val = row.get("ctr")
        row["ctr"] = float(ctr_val) if ctr_val not in (None, "") else self._safe_div(row["clicks"], row["impressions"])
        roas_val = row.get("roas")
        row["roas"] = float(roas_val) if roas_val not in (None, "") else self._safe_div(row["revenue"], row["spend"])
        row["cpm"] = self._safe_div(row["spend"], row["impressions"] / 1000 if row["impressions"] else 0)
        row["cpc"] = self._safe_div(row["spend"], row["clicks"])
        return row

    def _parse_date(self, value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if value in (None, ""):
            return datetime.utcnow()
        for fmt in ("%Y-%m-%d", "%m/%d/%Y"):
            try:
                return datetime.strptime(str(value), fmt)
            except ValueError:
                continue
        return datetime.utcnow()

    def _safe_div(self, numerator: float, denominator: float) -> float:
        return numerator / denominator if denominator else 0.0

    # ------------------------------------------------------------------
    def _summarize(self, rows: List[Dict[str, Any]], notes: List[str]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        overall = self._aggregate_metrics(rows)
        roas_by_date = self._aggregate_by(rows, "date", metrics=("spend", "revenue"))
        for item in roas_by_date:
            item["roas"] = self._safe_div(item["revenue"], item["spend"])
        roas_trend_sample = roas_by_date[-14:]

        window_stats = self._window_stats(rows)
        audience_window = self._group_window_stats(rows, "audience_type", window_stats["recent_rows"], window_stats["prior_rows"])
        creative_window = self._group_window_stats(rows, "creative_type", window_stats["recent_rows"], window_stats["prior_rows"])
        campaign_window = self._group_window_stats(rows, "campaign_name", window_stats["recent_rows"], window_stats["prior_rows"])

        low_ctr_threshold = self.analysis_cfg.get("low_ctr_threshold", 0.008)
        low_ctr_campaigns = self._low_ctr_campaigns(rows, low_ctr_threshold)
        high_ctr_messages = self._high_ctr_messages(rows)

        trend_highlights = self._build_trend_highlights(window_stats)

        summary = {
            "overall_stats": overall,
            "trend_highlights": trend_highlights,
            "roas_by_date": [
                {
                    "date": item["date"].date().isoformat(),
                    "roas": round(item["roas"], 3),
                    "spend": round(item["spend"], 2),
                }
                for item in roas_trend_sample
            ],
            "window_comparison": window_stats["window_metrics"],
            "low_ctr_campaigns": low_ctr_campaigns,
            "high_ctr_messages": high_ctr_messages,
            "data_quality_notes": notes,
        }

        aggregates = {
            "roas_trend": roas_by_date,
            "window": window_stats,
            "audience_window": audience_window,
            "creative_window": creative_window,
            "campaign_window": campaign_window,
            "low_ctr_threshold": low_ctr_threshold,
        }

        return summary, aggregates

    def _aggregate_metrics(self, rows: List[Dict[str, Any]]) -> Dict[str, float]:
        spend = sum(r.get("spend", 0) for r in rows)
        revenue = sum(r.get("revenue", 0) for r in rows)
        impressions = sum(r.get("impressions", 0) for r in rows)
        clicks = sum(r.get("clicks", 0) for r in rows)
        purchases = sum(r.get("purchases", 0) for r in rows)
        ctr = self._safe_div(clicks, impressions)
        roas = self._safe_div(revenue, spend)
        cpa = self._safe_div(spend, purchases)
        return {
            "spend": spend,
            "revenue": revenue,
            "impressions": impressions,
            "clicks": clicks,
            "purchases": purchases,
            "ctr": ctr,
            "roas": roas,
            "cpa": cpa,
        }

    def _aggregate_by(self, rows: List[Dict[str, Any]], key: str, metrics: Tuple[str, ...]) -> List[Dict[str, Any]]:
        bucket: Dict[Any, Dict[str, float]] = defaultdict(lambda: {m: 0.0 for m in metrics})
        order: List[Any] = []
        for row in rows:
            group_key = row.get(key)
            if group_key not in bucket:
                order.append(group_key)
            for metric in metrics:
                bucket[group_key][metric] += row.get(metric, 0)
        if not order:
            return []
        first = order[0]
        if isinstance(first, datetime):
            sorted_keys = sorted(order)
        else:
            sorted_keys = sorted(order, key=lambda value: str(value))
        return [
            {**bucket[group_key], key: group_key}
            for group_key in sorted_keys
        ]

    def _window_stats(self, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not rows:
            empty_metrics = self._aggregate_metrics([])
            return {
                "recent_rows": [],
                "prior_rows": [],
                "window_metrics": {"recent": empty_metrics, "prior": empty_metrics, "delta": {"roas": 0, "ctr": 0}},
            }
        window_days = int(self.analysis_cfg.get("roas_window_days", 7))
        max_date = rows[-1]["date"]
        cutoff = max_date - timedelta(days=window_days - 1)
        recent_rows = [row for row in rows if row["date"] >= cutoff]
        prior_rows = [row for row in rows if row["date"] < cutoff]
        recent_metrics = self._aggregate_metrics(recent_rows)
        prior_metrics = self._aggregate_metrics(prior_rows)
        delta = {
            "roas": recent_metrics["roas"] - prior_metrics["roas"],
            "ctr": recent_metrics["ctr"] - prior_metrics["ctr"],
        }
        return {
            "recent_rows": recent_rows,
            "prior_rows": prior_rows,
            "window_metrics": {
                "recent": recent_metrics,
                "prior": prior_metrics,
                "delta": delta,
            },
        }

    def _group_window_stats(
        self,
        rows: List[Dict[str, Any]],
        group_col: str,
        recent_rows: List[Dict[str, Any]],
        prior_rows: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        def compute(rows_slice: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
            grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
            for row in rows_slice:
                grouped[row.get(group_col, "Unknown")].append(row)
            return {key: self._aggregate_metrics(value) for key, value in grouped.items()}

        recent_stats = compute(recent_rows)
        prior_stats = compute(prior_rows)
        groups = set(recent_stats) | set(prior_stats)
        records: List[Dict[str, Any]] = []
        for group in groups:
            record: Dict[str, Any] = {"group": group}
            for label, stats_map in (("recent", recent_stats), ("prior", prior_stats)):
                metrics = stats_map.get(group, {})
                for key, value in metrics.items():
                    record[f"{key}_{label}"] = value
            records.append(record)
        return records

    def _low_ctr_campaigns(self, rows: List[Dict[str, Any]], threshold: float) -> List[Dict[str, Any]]:
        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for row in rows:
            grouped[row.get("campaign_name", "Unknown")].append(row)
        results = []
        for campaign, grp in grouped.items():
            metrics = self._aggregate_metrics(grp)
            ctr = self._safe_div(metrics["clicks"], metrics["impressions"])
            if ctr < threshold:
                latest = max(grp, key=lambda r: r["date"])
                results.append(
                    {
                        "campaign_name": campaign,
                        "ctr": round(ctr, 4),
                        "spend": round(metrics["spend"], 2),
                        "audience_type": latest.get("audience_type", "Unknown"),
                        "creative_type": latest.get("creative_type", "Unknown"),
                        "creative_message": latest.get("creative_message", ""),
                    }
                )
        return sorted(results, key=lambda r: r["ctr"])[:5]

    def _high_ctr_messages(self, rows: List[Dict[str, Any]], top_n: int = 10) -> List[str]:
        ranked = sorted(rows, key=lambda r: r.get("ctr", 0), reverse=True)
        return [str(r.get("creative_message", "")) for r in ranked[:top_n] if r.get("creative_message")]

    def _build_trend_highlights(self, window_stats: Dict[str, Any]) -> List[str]:
        delta = window_stats.get("window_metrics", {}).get("delta", {})
        roas_delta = delta.get("roas", 0)
        ctr_delta = delta.get("ctr", 0)
        highlights = []
        if roas_delta < 0:
            highlights.append(f"ROAS decreased by {abs(roas_delta):.2f} in the last window.")
        else:
            highlights.append(f"ROAS improved by {roas_delta:.2f} in the last window.")
        if ctr_delta < 0:
            highlights.append(f"CTR declined by {abs(ctr_delta) * 100:.1f} bps in recent days.")
        else:
            highlights.append(f"CTR improved by {ctr_delta * 100:.1f} bps recently.")
        return highlights