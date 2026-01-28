import re
from typing import List

from jobbot.domain.text import normalize_text, keyword_in_text


def extract_keywords(resume_text: str, role_terms: List[str], custom_terms: List[str], skills: List[str]) -> List[str]:
    keywords = set()
    for term in role_terms + custom_terms:
        if term:
            keywords.add(normalize_text(term))

    resume_norm = normalize_text(resume_text)
    for skill in skills:
        skill_norm = normalize_text(skill)
        if skill_norm and keyword_in_text(skill_norm, resume_norm):
            keywords.add(skill_norm)

    return sorted(k for k in keywords if k)
