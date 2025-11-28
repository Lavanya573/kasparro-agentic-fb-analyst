from __future__ import annotations

import random
from pathlib import Path
from typing import Any, Dict, List

from .data_agent import DataContext
from ..utils.text import extract_top_keywords


class CreativeAgent:
    CTA_LIBRARY = [
        "Shop Now",
        "Upgrade Today",
        "Claim Your Fit",
        "Learn More",
        "See Details",
    ]

    def __init__(self, config: Dict[str, Any], prompt_path: str) -> None:
        self.config = config
        self.output_cfg = config.get("output", {})
        self.prompt = Path(prompt_path).read_text(encoding="utf-8")
        self.rng = random.Random(config.get("seed", 42))

    def generate(self, context: DataContext) -> List[Dict[str, Any]]:
        campaigns = context.summary.get("low_ctr_campaigns", [])
        if not campaigns:
            return []
        styles = self.output_cfg.get("suggestion_styles", [])
        max_ideas = int(self.output_cfg.get("max_creative_ideas_per_campaign", 3))
        high_keywords = extract_top_keywords(context.summary.get("high_ctr_messages", []), top_n=8)

        recs: List[Dict[str, Any]] = []
        for campaign in campaigns:
            ideas = []
            for style in styles[:max_ideas]:
                idea = self._build_idea(campaign, style, high_keywords)
                ideas.append(idea)
            recs.append(
                {
                    "campaign": campaign.get("campaign_name"),
                    "reason": f"CTR at {campaign.get('ctr', 0)*100:.2f}% is below the {self.output_cfg.get('low_ctr_threshold_override', context.aggregates.get('low_ctr_threshold', 0.008))*100:.1f}% threshold.",
                    "ideas": ideas,
                }
            )
        return recs

    def _build_idea(self, campaign: Dict[str, Any], style: str, keywords: List[str]) -> Dict[str, str]:
        keyword = keywords[self.rng.randrange(len(keywords))] if keywords else campaign.get("creative_message", "comfort")
        audience = campaign.get("audience_type", "core audience")
        creative_type = campaign.get("creative_type", "image")
        base = campaign.get("creative_message", "premium comfort")

        if style == "urgency_offer":
            headline = f"Last Chance for {keyword.title()} Comfort"
            text = f"{audience} shoppers get an extra fit upgrade when you choose our {creative_type} set inspired by '{base}'."
            cta = "Claim Your Fit"
        elif style == "social_proof":
            headline = f"{keyword.title()} Fans Love the Fit"
            text = f"Join thousands rating us 5-stars for breathable support. Highlight real reviews next to the {creative_type} creative."
            cta = "See Reviews"
        else:  # education_hook
            headline = f"Why {keyword.title()} Fabric Matters"
            text = f"Lead with a quick explainer on how the fabric tech solves daily discomfort, then show the hero product referenced in '{base}'."
            cta = "Learn More"

        return {
            "angle": style,
            "headline": headline,
            "primary_text": text,
            "cta": cta,
        }