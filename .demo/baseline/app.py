import os

from flask import Flask, request, jsonify
from models import TaskDB
from utils import parse_date, format_task, is_overdue

app = Flask(__name__)
db = TaskDB()

TITLE_MAX_LEN = 200


@app.route("/health")
def health():
    """Return service health and environment info."""
    return jsonify({
        "status": "ok",
        "env": os.environ.get("FLASK_ENV", "unknown"),
    })


@app.route("/tasks", methods=["GET"])
def get_tasks():
    """Return all tasks."""
    tasks = [format_task(r) for r in db.all()]
    return jsonify(tasks)


@app.route("/tasks", methods=["POST"])
def create_task():
    """Create a new task; requires a non-empty title."""
    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    if not title:
        return jsonify({"error": "title is required"}), 422
    if len(title) > TITLE_MAX_LEN:
        return jsonify({"error": f"title must be {TITLE_MAX_LEN} characters or fewer"}), 422
    due_date = data.get("due_date")
    if due_date is not None and parse_date(due_date) is None:
        return jsonify({"error": "due_date must be YYYY-MM-DD"}), 422
    task = db.create(title, due_date or None)
    return jsonify(format_task(task)), 201


@app.route("/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    """Return a single task by id."""
    task = db.find(task_id)
    if not task:
        return jsonify({"error": "not found"}), 404
    result = format_task(task)
    result["overdue"] = is_overdue(result)
    return jsonify(result)


@app.route("/tasks/<int:task_id>", methods=["PATCH"])
def update_task(task_id):
    """Update a task's title and/or done status."""
    data = request.get_json(silent=True) or {}
    title = data.get("title")
    if title is not None:
        title = title.strip()
        if not title:
            return jsonify({"error": "title cannot be empty"}), 422
        if len(title) > TITLE_MAX_LEN:
            return jsonify({"error": f"title must be {TITLE_MAX_LEN} characters or fewer"}), 422
    task = db.update(task_id, done=data.get("done"), title=title)
    if not task:
        return jsonify({"error": "not found"}), 404
    return jsonify(format_task(task))


@app.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    """Permanently delete a task by id."""
    task = db.find(task_id)
    if not task:
        return jsonify({"error": "not found"}), 404
    db.delete(task_id)
    return "", 204


if __name__ == "__main__":
    app.run(debug=True, port=5000)
