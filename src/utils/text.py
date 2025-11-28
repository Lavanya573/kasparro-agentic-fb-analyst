from __future__ import annotations

import re
from collections import Counter
from typing import Iterable, List

STOP_WORDS = {
    "the",
    "and",
    "for",
    "to",
    "your",
    "our",
    "you",
    "with",
    "a",
    "an",
    "of",
    "in",
    "on",
    "get",
    "shop",
}


def extract_top_keywords(messages: Iterable[str], top_n: int = 5) -> List[str]:
    tokens = []
    for message in messages:
        cleaned = re.sub(r"[^a-zA-Z ]", " ", str(message).lower())
        tokens.extend([t for t in cleaned.split() if t and t not in STOP_WORDS])
    if not tokens:
        return []
    counts = Counter(tokens)
    return [token for token, _ in counts.most_common(top_n)]