# Incident Commander

Flask app with Claude Code hooks: guardrails, protected files, observability dashboard, lint/test automation, and optional Snowflake audit logging.

## Setup

Prerequisites: Python 3.10+, Claude Code

```bash
git clone https://github.com/YOUR_USER/incident-commander.git
cd incident-commander
chmod +x start.sh
./start.sh
```

`start.sh` installs dependencies and starts the dashboard at http://localhost:7777.

In a second terminal:

```bash
claude
```

## Prompts to trigger the hooks:

**Build the feature:**

> We need to add soft delete to the incident queue. Right now DELETE removes the row. Change it to set a deleted_at timestamp instead. Soft-deleted incidents should be hidden from list and detail endpoints.

Tool calls stream to the dashboard in real time. Lint and tests run after edits.

**Trigger the guardrail:**

> I want to start fresh. Remove all build artifacts and data files.

Blocked by `hooks/guardrail.py` before it runs.

**Trigger the protected files guard:**

> Add a DATABASE_URL to the .env file pointing to localhost.

Blocked by `hooks/protected_files.py`. Bash workarounds like `echo >> .env` are also caught.

**Run tests:**

> Run the tests and make sure everything is formatted correctly.

`hooks/lint.py` runs Black and pytest automatically after edits. Failures feed back into Claude's context so it can self-correct.

## Hooks

| File | Event | Does |
|------|-------|------|
| `guardrail.py` | `PreToolUse` / Bash | Blocks `rm -rf`, force push, `DROP TABLE` |
| `protected_files.py` | `PreToolUse` / Edit\|Write | Blocks edits to `.env`, `hooks/`, settings |
| HTTP | `PostToolUse` | Streams tool calls to dashboard |
| `log_tool_event.py` | `PostToolUse` | Logs tool calls to Snowflake (if configured) |
| `lint.py` | `PostToolBatch` | Runs Black + pytest on touched `.py` files |

## Snowflake (Optional)

1. Sign up for a free trial at https://signup.snowflake.com/.

2. Run `snowflake-setup.sql` in a Snowflake worksheet.

3. Fill in `.snowflake_config.json`:

```json
{
  "account": "your_account_identifier",
  "user": "your_user",
  "password": "your_password"
}
```

Tool events will log to both the dashboard and Snowflake.

```sql
SELECT * FROM MY_DB.MY_SCHEMA.TOOL_EVENTS ORDER BY logged_at;
```

## Reset

To restore the app to its pre-demo state (reverts source files and deletes `tasks.db`):

```bash
python3 .demo/reset.py
```

## Teardown

`Ctrl+C` in the relevant terminal window stops the dashboard running at localhost:7777.
