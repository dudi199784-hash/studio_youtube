from __future__ import annotations

import sqlite3
from pathlib import Path

from core.youtube.models import (
    AgentMetric,
    ProjectStatus,
    TaskStatus,
    YouTubeProject,
    YTTask,
    project_from_row,
    utc_now,
)


class YouTubeDatabase:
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
                CREATE TABLE IF NOT EXISTS yt_projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    keyword TEXT NOT NULL,
                    status TEXT NOT NULL,
                    idea TEXT DEFAULT '',
                    story TEXT DEFAULT '',
                    synopsis TEXT DEFAULT '',
                    conti TEXT DEFAULT '',
                    project_dir TEXT DEFAULT '',
                    manifest TEXT DEFAULT '',
                    story_rejections INTEGER DEFAULT 0,
                    synopsis_rejections INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS yt_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    agent TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL,
                    result TEXT DEFAULT '',
                    tokens_est INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES yt_projects(id)
                );

                CREATE TABLE IF NOT EXISTS yt_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id INTEGER NOT NULL,
                    agent TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (project_id) REFERENCES yt_projects(id)
                );

                CREATE TABLE IF NOT EXISTS yt_agent_metrics (
                    agent_id TEXT PRIMARY KEY,
                    tasks_done INTEGER DEFAULT 0,
                    tasks_failed INTEGER DEFAULT 0,
                    reviews_pass INTEGER DEFAULT 0,
                    reviews_reject INTEGER DEFAULT 0,
                    tokens_est INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'active',
                    updated_at TEXT NOT NULL
                );
                """
            )

    def create_project(self, keyword: str) -> YouTubeProject:
        now = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO yt_projects (keyword, status, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (keyword, ProjectStatus.IDEATION.value, now, now),
            )
            project_id = cursor.lastrowid
        return self.get_project(project_id)

    def get_project(self, project_id: int) -> YouTubeProject:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM yt_projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise ValueError(f"Project {project_id} not found")
        return project_from_row(row)

    def list_projects(self, limit: int = 20) -> list[YouTubeProject]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM yt_projects ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [project_from_row(row) for row in rows]

    def update_project(self, project_id: int, **fields: object) -> YouTubeProject:
        fields["updated_at"] = utc_now()
        if "status" in fields and isinstance(fields["status"], ProjectStatus):
            fields["status"] = fields["status"].value
        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [project_id]
        with self.connect() as conn:
            conn.execute(f"UPDATE yt_projects SET {assignments} WHERE id = ?", values)
        return self.get_project(project_id)

    def create_task(self, project_id: int, agent: str, title: str) -> YTTask:
        now = utc_now()
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO yt_tasks (project_id, agent, title, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (project_id, agent, title, TaskStatus.PENDING.value, now, now),
            )
            task_id = cursor.lastrowid
        return self.get_task(task_id)

    def get_task(self, task_id: int) -> YTTask:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM yt_tasks WHERE id = ?", (task_id,)).fetchone()
        if row is None:
            raise ValueError(f"Task {task_id} not found")
        return YTTask(
            id=row["id"],
            project_id=row["project_id"],
            agent=row["agent"],
            title=row["title"],
            status=TaskStatus(row["status"]),
            result=row["result"] or "",
            tokens_est=int(row["tokens_est"] or 0),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def update_task(
        self,
        task_id: int,
        *,
        status: TaskStatus | None = None,
        result: str | None = None,
        tokens_est: int | None = None,
    ) -> YTTask:
        fields: dict[str, object] = {"updated_at": utc_now()}
        if status is not None:
            fields["status"] = status.value
        if result is not None:
            fields["result"] = result
        if tokens_est is not None:
            fields["tokens_est"] = tokens_est
        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [task_id]
        with self.connect() as conn:
            conn.execute(f"UPDATE yt_tasks SET {assignments} WHERE id = ?", values)
        return self.get_task(task_id)

    def list_tasks(self, project_id: int) -> list[YTTask]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM yt_tasks WHERE project_id = ? ORDER BY id ASC",
                (project_id,),
            ).fetchall()
        return [
            YTTask(
                id=row["id"],
                project_id=row["project_id"],
                agent=row["agent"],
                title=row["title"],
                status=TaskStatus(row["status"]),
                result=row["result"] or "",
                tokens_est=int(row["tokens_est"] or 0),
                created_at=row["created_at"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def log(self, project_id: int, agent: str, message: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO yt_logs (project_id, agent, message, created_at) VALUES (?, ?, ?, ?)",
                (project_id, agent, message, utc_now()),
            )

    def list_logs(self, project_id: int) -> list[tuple[str, str, str]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT agent, message, created_at FROM yt_logs WHERE project_id = ? ORDER BY id ASC",
                (project_id,),
            ).fetchall()
        return [(row["agent"], row["message"], row["created_at"]) for row in rows]

    def get_agent_metric(self, agent_id: str) -> AgentMetric:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM yt_agent_metrics WHERE agent_id = ?",
                (agent_id,),
            ).fetchone()
        if row is None:
            return AgentMetric(agent_id=agent_id)
        return AgentMetric(
            agent_id=row["agent_id"],
            tasks_done=int(row["tasks_done"]),
            tasks_failed=int(row["tasks_failed"]),
            reviews_pass=int(row["reviews_pass"]),
            reviews_reject=int(row["reviews_reject"]),
            tokens_est=int(row["tokens_est"]),
            status=row["status"],
            updated_at=row["updated_at"],
        )

    def upsert_agent_metric(self, metric: AgentMetric) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO yt_agent_metrics
                    (agent_id, tasks_done, tasks_failed, reviews_pass, reviews_reject,
                     tokens_est, status, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(agent_id) DO UPDATE SET
                    tasks_done = excluded.tasks_done,
                    tasks_failed = excluded.tasks_failed,
                    reviews_pass = excluded.reviews_pass,
                    reviews_reject = excluded.reviews_reject,
                    tokens_est = excluded.tokens_est,
                    status = excluded.status,
                    updated_at = excluded.updated_at
                """,
                (
                    metric.agent_id,
                    metric.tasks_done,
                    metric.tasks_failed,
                    metric.reviews_pass,
                    metric.reviews_reject,
                    metric.tokens_est,
                    metric.status,
                    utc_now(),
                ),
            )

    def list_agent_metrics(self) -> list[AgentMetric]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM yt_agent_metrics ORDER BY agent_id").fetchall()
        return [
            AgentMetric(
                agent_id=row["agent_id"],
                tasks_done=int(row["tasks_done"]),
                tasks_failed=int(row["tasks_failed"]),
                reviews_pass=int(row["reviews_pass"]),
                reviews_reject=int(row["reviews_reject"]),
                tokens_est=int(row["tokens_est"]),
                status=row["status"],
                updated_at=row["updated_at"],
            )
            for row in rows
        ]
