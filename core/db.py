from __future__ import annotations

import sqlite3
from typing import Optional
from pathlib import Path
from typing import Iterable

from core.models import (
    Approval,
    ApprovalDecision,
    Goal,
    GoalStatus,
    Task,
    TaskStatus,
    AgentLog,
    goal_from_row,
    utc_now,
)


class Database:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS goals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    length TEXT NOT NULL,
                    status TEXT NOT NULL,
                    outline TEXT DEFAULT '',
                    research TEXT DEFAULT '',
                    draft TEXT DEFAULT '',
                    final_post TEXT DEFAULT '',
                    sns_posts TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal_id INTEGER NOT NULL,
                    agent TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (goal_id) REFERENCES goals(id)
                );

                CREATE TABLE IF NOT EXISTS approvals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal_id INTEGER NOT NULL,
                    agent TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    note TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (goal_id) REFERENCES goals(id)
                );

                CREATE TABLE IF NOT EXISTS agent_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    goal_id INTEGER NOT NULL,
                    agent TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (goal_id) REFERENCES goals(id)
                );
                """
            )

    def create_goal(self, topic: str, length: str) -> Goal:
        now = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO goals (topic, length, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (topic, length, GoalStatus.PLANNING.value, now, now),
            )
            goal_id = cursor.lastrowid
        return self.get_goal(goal_id)

    def get_goal(self, goal_id: int) -> Goal:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM goals WHERE id = ?", (goal_id,)).fetchone()
        if row is None:
            raise ValueError(f"Goal {goal_id} not found")
        return goal_from_row(row)

    def list_goals(self, limit: int = 20) -> list[Goal]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM goals ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [goal_from_row(row) for row in rows]

    def update_goal(
        self,
        goal_id: int,
        *,
        status: GoalStatus | None = None,
        outline: str | None = None,
        research: str | None = None,
        draft: str | None = None,
        final_post: str | None = None,
        sns_posts: str | None = None,
    ) -> Goal:
        goal = self.get_goal(goal_id)
        fields: dict[str, object] = {"updated_at": utc_now()}
        if status is not None:
            fields["status"] = status.value
        if outline is not None:
            fields["outline"] = outline
        if research is not None:
            fields["research"] = research
        if draft is not None:
            fields["draft"] = draft
        if final_post is not None:
            fields["final_post"] = final_post
        if sns_posts is not None:
            fields["sns_posts"] = sns_posts

        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [goal_id]
        with self.connect() as conn:
            conn.execute(f"UPDATE goals SET {assignments} WHERE id = ?", values)
        return self.get_goal(goal_id)

    def create_task(self, goal_id: int, agent: str, title: str) -> Task:
        now = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (goal_id, agent, title, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (goal_id, agent, title, TaskStatus.PENDING.value, now, now),
            )
            task_id = cursor.lastrowid
        return self.get_task(task_id)

    def get_task(self, task_id: int) -> Task:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"Task {task_id} not found")
        return Task(
            id=row["id"],
            goal_id=row["goal_id"],
            agent=row["agent"],
            title=row["title"],
            status=TaskStatus(row["status"]),
            result=row["result"] or "",
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_tasks(self, goal_id: int) -> list[Task]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE goal_id = ? ORDER BY id ASC",
                (goal_id,),
            ).fetchall()
        return [
            Task(
                id=row["id"],
                goal_id=row["goal_id"],
                agent=row["agent"],
                title=row["title"],
                status=TaskStatus(row["status"]),
                result=row["result"] or "",
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def update_task(
        self,
        task_id: int,
        *,
        status: TaskStatus | None = None,
        result: str | None = None,
    ) -> Task:
        fields: dict[str, object] = {"updated_at": utc_now()}
        if status is not None:
            fields["status"] = status.value
        if result is not None:
            fields["result"] = result
        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [task_id]
        with self.connect() as conn:
            conn.execute(f"UPDATE tasks SET {assignments} WHERE id = ?", values)
        return self.get_task(task_id)

    def create_approval(self, goal_id: int, agent: str, note: str = "") -> Approval:
        now = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO approvals (goal_id, agent, decision, note, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (goal_id, agent, ApprovalDecision.PENDING.value, note, now),
            )
            approval_id = cursor.lastrowid
        return self.get_approval(approval_id)

    def get_approval(self, approval_id: int) -> Approval:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
        if row is None:
            raise ValueError(f"Approval {approval_id} not found")
        return Approval(
            id=row["id"],
            goal_id=row["goal_id"],
            agent=row["agent"],
            decision=ApprovalDecision(row["decision"]),
            note=row["note"] or "",
            created_at=row["created_at"],
        )

    def get_latest_pending_approval(self, goal_id: int) -> Approval | None:
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM approvals
                WHERE goal_id = ? AND decision = ?
                ORDER BY id DESC LIMIT 1
                """,
                (goal_id, ApprovalDecision.PENDING.value),
            ).fetchone()
        if row is None:
            return None
        return Approval(
            id=row["id"],
            goal_id=row["goal_id"],
            agent=row["agent"],
            decision=ApprovalDecision(row["decision"]),
            note=row["note"] or "",
            created_at=row["created_at"],
        )

    def update_approval(self, approval_id: int, decision: ApprovalDecision, note: str = "") -> Approval:
        with self.connect() as conn:
            conn.execute(
                "UPDATE approvals SET decision = ?, note = ? WHERE id = ?",
                (decision.value, note, approval_id),
            )
        return self.get_approval(approval_id)

    def log(self, goal_id: int, agent: str, message: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO agent_logs (goal_id, agent, message, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (goal_id, agent, message, utc_now()),
            )

    def list_logs(self, goal_id: int) -> list[AgentLog]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM agent_logs WHERE goal_id = ? ORDER BY id ASC",
                (goal_id,),
            ).fetchall()
        return [
            AgentLog(
                id=row["id"],
                goal_id=row["goal_id"],
                agent=row["agent"],
                message=row["message"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
