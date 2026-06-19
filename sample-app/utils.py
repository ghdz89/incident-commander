from datetime import datetime
from typing import Optional


def parse_date(date_str: Optional[str]) -> Optional[datetime.date]:
    """Parse a YYYY-MM-DD string into a date, returning None for blank, None, or invalid input."""
    if not date_str:
        return None
    try:
        return datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return None


def format_task(row) -> Optional[dict]:
    """Convert a sqlite3.Row to a plain dict; return None if row is None."""
    if row is None:
        return None
    return {
        "id":         row["id"],
        "title":      row["title"],
        "due_date":   row["due_date"],
        "done":       bool(row["done"]),
        "created_at": row["created_at"],
        "deleted_at": row["deleted_at"],
    }


def is_overdue(task: dict) -> bool:
    """Return True if the task has a due date that is in the past."""
    due = parse_date(task.get("due_date"))
    if due is None:
        return False
    return due < datetime.now().date()
