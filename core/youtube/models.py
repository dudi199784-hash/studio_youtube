from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
import json


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ProjectStatus(str, Enum):
    IDEATION = "ideation"
    STORY_DRAFT = "story_draft"
    STORY_REVIEW = "story_review"
    SYNOPSIS = "synopsis"
    SYNOPSIS_REVIEW = "synopsis_review"
    ASSETS = "assets"
    HR_REVIEW = "hr_review"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_NEW_IDEA = "needs_new_idea"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    FAILED = "failed"


class ReviewDecision(str, Enum):
    PASS = "pass"
    REJECT = "reject"


@dataclass
class ReviewResult:
    decision: ReviewDecision
    score: int
    reason: str
    feedback: str = ""

    @classmethod
    def from_llm_json(cls, text: str) -> ReviewResult:
        raw = text.strip()
        if "```" in raw:
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError:
            lowered = text.lower()
            if "pass" in lowered or "통과" in text:
                return cls(ReviewDecision.PASS, 75, "parsed from text")
            return cls(ReviewDecision.REJECT, 40, "parse failed", feedback=text[:500])
        decision = ReviewDecision(data.get("decision", "reject"))
        return cls(
            decision=decision,
            score=int(data.get("score", 0)),
            reason=str(data.get("reason", "")),
            feedback=str(data.get("feedback", "")),
        )


@dataclass
class YouTubeProject:
    id: int
    keyword: str
    status: ProjectStatus
    idea: str = ""
    story: str = ""
    synopsis: str = ""
    conti: str = ""
    project_dir: str = ""
    manifest: str = ""
    story_rejections: int = 0
    synopsis_rejections: int = 0
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)


@dataclass
class YTTask:
    id: int
    project_id: int
    agent: str
    title: str
    status: TaskStatus
    result: str = ""
    tokens_est: int = 0
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)


@dataclass
class AgentMetric:
    agent_id: str
    tasks_done: int = 0
    tasks_failed: int = 0
    reviews_pass: int = 0
    reviews_reject: int = 0
    tokens_est: int = 0
    status: str = "active"
    updated_at: str = field(default_factory=utc_now)


@dataclass
class ChannelProfile:
    name: str
    concept: str
    tone: str
    audience: str
    video_length_minutes: int
    forbidden: list[str]
    thumbnail_style: str


@dataclass
class YouTubeContext:
    keyword: str
    channel: ChannelProfile
    scene_count: int = 6
    idea: str = ""
    story: str = ""
    synopsis: str = ""
    conti: str = ""
    feedback: str = ""
    revision_note: str = ""


@dataclass
class ProjectRunResult:
    project_id: int
    status: ProjectStatus
    output_files: list[str] = field(default_factory=list)
    message: str = ""
    project_dir: str = ""


def project_from_row(row: Any) -> YouTubeProject:
    return YouTubeProject(
        id=row["id"],
        keyword=row["keyword"],
        status=ProjectStatus(row["status"]),
        idea=row["idea"] or "",
        story=row["story"] or "",
        synopsis=row["synopsis"] or "",
        conti=row["conti"] or "",
        project_dir=row["project_dir"] or "",
        manifest=row["manifest"] or "",
        story_rejections=int(row["story_rejections"] or 0),
        synopsis_rejections=int(row["synopsis_rejections"] or 0),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
