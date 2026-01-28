import re
from typing import List

import feedparser
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from jobbot.domain.models import JobListing
from jobbot.domain.text import clean_whitespace


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    return soup.get_text(" ", strip=True)


def parse_date(value: str) -> str:
    if not value:
        return ""
    try:
        return date_parser.parse(value).date().isoformat()
    except Exception:
        return ""


def split_title_company(title: str) -> tuple[str, str]:
    if ":" in title:
        parts = [p.strip() for p in title.split(":", 1)]
        if len(parts) == 2 and parts[0] and parts[1]:
            return parts[1], parts[0]
    if " at " in title.lower():
        parts = re.split(r"\s+at\s+", title, maxsplit=1, flags=re.IGNORECASE)
        if len(parts) == 2 and parts[0] and parts[1]:
            return parts[0].strip(), parts[1].strip()
    return title.strip(), ""


class RssSource:
    def __init__(self, name: str, url: str) -> None:
        self._name = name
        self._url = url

    def fetch_listings(self) -> List[JobListing]:
        feed = feedparser.parse(self._url)
        listings: List[JobListing] = []
        for entry in feed.entries:
            title_raw = (entry.get("title") or "").strip()
            if not title_raw:
                continue
            title, company = split_title_company(title_raw)
            summary = entry.get("summary") or entry.get("description") or ""
            summary_text = clean_whitespace(html_to_text(summary))
            link = (entry.get("link") or "").strip()
            posted = parse_date(entry.get("published") or entry.get("updated"))
            listings.append(
                JobListing(
                    title=title,
                    company=company,
                    summary=summary_text,
                    url=link,
                    source=self._name,
                    date_posted=posted,
                )
            )
        return listings
