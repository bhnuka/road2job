from dataclasses import dataclass


@dataclass(frozen=True)
class JobListing:
    title: str
    company: str
    summary: str
    url: str
    source: str
    date_posted: str


@dataclass(frozen=True)
class Job:
    title: str
    company: str
    location: str
    work_type: str
    url: str
    source: str
    date_posted: str
    salary: str
    summary: str
    score: float
