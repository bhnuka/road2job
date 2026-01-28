import re


def normalize_text(text: str) -> str:
    text = (text or "").lower()
    text = text.replace("\u2019", "'")
    text = re.sub(r"[^a-z0-9+.#/ ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def sanitize_text(text: str) -> str:
    if not text:
        return ""
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"[\u2022\u00b7]", "|", text)
    return clean_whitespace(text)


def keyword_in_text(keyword: str, text: str) -> bool:
    if not keyword:
        return False
    if re.fullmatch(r"[a-z0-9 ]+", keyword):
        return re.search(rf"\b{re.escape(keyword)}\b", text) is not None
    return keyword in text
