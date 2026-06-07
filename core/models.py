from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class GoalStatus(str, Enum):
    PLANNING = "planning"
    RESEARCHING = "researching"
    WRITING = "writing"
    EDITING = "editing"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    PUBLISHING = "publishing"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    FAILED = "failed"


class ApprovalDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass
class Goal:
    id: int
    topic: str
    length: str
    status: GoalStatus
    outline: str = ""
    research: str = ""
    draft: str = ""
    final_post: str = ""
    sns_posts: str = ""
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)


@dataclass
class Task:
    id: int
    goal_id: int
    agent: str
    title: str
    status: TaskStatus
    result: str = ""
    created_at: str = field(default_factory=utc_now)
    updated_at: str = field(default_factory=utc_now)


@dataclass
class Approval:
    id: int
    goal_id: int
    agent: str
    decision: ApprovalDecision
    note: str = ""
    created_at: str = field(default_factory=utc_now)


@dataclass
class AgentLog:
    id: int
    goal_id: int
    agent: str
    message: str
    created_at: str = field(default_factory=utc_now)


@dataclass
class ContentContext:
    topic: str
    length: str
    target_words: int
    sns_count: int
    outline: str = ""
    research: str = ""
    draft: str = ""
    final_post: str = ""
    feedback: str = ""


@dataclass
class RunResult:
    goal_id: int
    status: GoalStatus
    output_files: list[str] = field(default_factory=list)
    message: str = ""


def goal_from_row(row: Any) -> Goal:
    return Goal(
        id=row["id"],
        topic=row["topic"],
        length=row["length"],
        status=GoalStatus(row["status"]),
        outline=row["outline"] or "",
        research=row["research"] or "",
        draft=row["draft"] or "",
        final_post=row["final_post"] or "",
        sns_posts=row["sns_posts"] or "",
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
