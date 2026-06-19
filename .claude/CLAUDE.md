# Incident Queue API

Internal API for tracking production incidents through triage, assignment, and resolution. Built with Python Flask and backed by SQLite. Used by the oncall team to log incidents, set severity deadlines, and mark them resolved.

## Codebase

| File | Purpose |
|------|---------|
| `sample-app/app.py` | Flask routes — all endpoints live here |
| `sample-app/models.py` | `TaskDB` class — all SQL lives here |
| `sample-app/utils.py` | Date parsing, incident formatting, overdue check |
| `sample-app/tests/test_app.py` | pytest suite |

## Running

```bash
cd sample-app && python3 app.py    # starts on port 5000
```

## Testing

```bash
cd sample-app && python3 -m pytest tests/test_app.py -v
```

Tests use a temporary SQLite database per test, so they don't touch the real `tasks.db`.

## Team conventions

- **SQL:** All queries must use parameterized statements (`?` placeholders). No string interpolation with user-supplied values.
- **Validation:** All POST and PATCH endpoints must validate required fields and reject malformed input with a clear error response (422).
- **Docstrings:** All functions and methods must have a one-line docstring.
- **Formatting:** Code is formatted with Black (line length 88). Run `black sample-app/` before finishing.
- **Tests:** New functionality requires tests. The soft-delete behavior has four cases to cover — they're documented in `tests/test_app.py`.
