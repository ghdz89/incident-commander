import os
import sqlite3
from typing import Optional

DB_PATH = os.path.join(os.path.dirname(__file__), "tasks.db")


class TaskDB:
    """SQLite-backed task store."""

    def __init__(self):
        """Initialize the database, creating the tasks table if needed."""
        self._init()

    def _conn(self):
        """Return a new database connection with row factory set."""
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self):
        """Create the tasks table if it does not exist."""
        with self._conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    title       TEXT    NOT NULL,
                    due_date    TEXT,
                    done        INTEGER NOT NULL DEFAULT 0,
                    created_at  TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    deleted_at  TEXT
                )
            """)

    def all(self):
        """Return all non-deleted tasks ordered by id."""
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM tasks WHERE deleted_at IS NULL ORDER BY id"
            ).fetchall()

    def find(self, task_id):
        """Return the non-deleted task with the given id, or None."""
        with self._conn() as conn:
            return conn.execute(
                "SELECT * FROM tasks WHERE id = ? AND deleted_at IS NULL",
                (task_id,),
            ).fetchone()

    def create(self, title: str, due_date: Optional[str] = None):
        """Insert a new task and return it."""
        with self._conn() as conn:
            cur = conn.execute(
                "INSERT INTO tasks (title, due_date) VALUES (?, ?)",
                (title, due_date),
            )
            last_id = cur.lastrowid
        return self.find(last_id)

    def update(self, task_id, *, done=None, title=None):
        """Update a task's done status and/or title; return the updated task or None."""
        task = self.find(task_id)
        if not task:
            return None
        new_done  = done  if done  is not None else task["done"]
        new_title = title if title is not None else task["title"]
        with self._conn() as conn:
            conn.execute(
                "UPDATE tasks SET done = ?, title = ? WHERE id = ?",
                (int(new_done), new_title, task_id),
            )
        return self.find(task_id)

    def soft_delete(self, task_id):
        """Set deleted_at timestamp on a task, returning True if a row was updated."""
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE tasks SET deleted_at = CURRENT_TIMESTAMP "
                "WHERE id = ? AND deleted_at IS NULL",
                (task_id,),
            )
            return cur.rowcount > 0
