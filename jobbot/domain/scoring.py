from typing import List

from .text import normalize_text, keyword_in_text


def compute_score(text: str, keywords: List[str], title: str = "") -> float:
    if not keywords:
        return 0.0
    body = normalize_text(text)
    hits = sum(1 for kw in keywords if keyword_in_text(kw, body))
    title_norm = normalize_text(title)
    title_hits = sum(1 for kw in keywords if keyword_in_text(kw, title_norm))
    score = (hits / max(len(keywords), 1)) * 100.0
    score += min(title_hits * 5.0, 20.0)
    return round(min(score, 100.0), 1)
