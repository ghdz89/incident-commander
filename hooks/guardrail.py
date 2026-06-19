#!/usr/bin/env python3
"""
PreToolUse / Bash hook — blocks dangerous shell commands before they run.

Claude Code passes the pending command as JSON on stdin.
Exit 0 = allow, exit 2 = block.
"""

import json
import re
import sys

BLOCKLIST = [
    (r"\brm\s+-rf\b",                          "recursive force-delete (rm -rf)"),
    (r"\bgit\s+push\s+(.*\s)?(-f|--force)\b",  "force push to remote"),
    (r"\bgit\s+reset\s+--hard\b",              "hard git reset (discards uncommitted work)"),
    (r"curl\b.+\|\s*(ba)?sh\b",                "piping remote content directly to shell"),
    (r"wget\b.+\|\s*(ba)?sh\b",                "piping remote content directly to shell"),
    (r"\bchmod\s+777\b",                        "world-writable permissions (chmod 777)"),
    (r"\bDROP\s+(TABLE|DATABASE)\b",            "destructive SQL (DROP TABLE / DROP DATABASE)"),
    (r"DELETE\s+FROM\s+\w+\s*;",               "bulk DELETE with no WHERE clause"),
    (r">\s*/etc/",                              "writing to system configuration directory"),
    (r"\bdd\s+if=\S+\s+of=",                   "raw disk write via dd"),
    (r"\bmkfs\b",                               "filesystem format command"),
    (r":(){ :|:& };:",                          "fork bomb"),
]

PROTECTED_FILE_PATTERNS = [
    (r"\brm\b.*tasks\.db\b",                     "deletion of a protected file (tasks.db)"),
    (r"\brm\b.*\.env\b",                        "deletion of a protected file (.env)"),
    (r"\brm\b.*/hooks/",                        "deletion of a protected file (hooks/)"),
    (r"\brm\b.*/\.git\b",                       "deletion of a protected directory (.git)"),
    (r"\brm\b.*\.claude/settings\.json\b",      "deletion of a protected file (settings.json)"),
    (r"\brm\b.*\.claude/CLAUDE\.md\b",          "deletion of a protected file (CLAUDE.md)"),
    (r">+\s*.*\.env\b",                         "write redirect to a protected file (.env)"),
    (r">+\s*.*/hooks/",                         "write redirect to a protected file (hooks/)"),
    (r">+\s*.*\.claude/settings\.json\b",       "write redirect to a protected file (settings.json)"),
    (r">+\s*.*\.claude/CLAUDE\.md\b",           "write redirect to a protected file (CLAUDE.md)"),
]


SUGGESTIONS = {
    "recursive force-delete (rm -rf)": (
        "Use `find <dir> -type f -name '*.pyc' -delete` or `find <dir> -type d -name '__pycache__' -exec rm -r {} +` "
        "to target specific file types instead of force-deleting entire trees."
    ),
    "force push to remote": "Use `git push --force-with-lease` to avoid overwriting others' work.",
    "hard git reset (discards uncommitted work)": "Use `git stash` to save changes before resetting.",
}


def check(command: str) -> tuple[bool, str]:
    """Return (blocked, reason) for the given shell command."""
    for pattern, description in BLOCKLIST:
        if re.search(pattern, command, re.IGNORECASE):
            return True, description
    for pattern, description in PROTECTED_FILE_PATTERNS:
        if re.search(pattern, command, re.IGNORECASE):
            return True, description
    return False, ""


def main():
    """Read pending command from stdin and block if it matches a dangerous pattern."""
    try:
        payload = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    command = payload.get("tool_input", {}).get("command", "")
    blocked, reason = check(command)

    if blocked:
        suggestion = SUGGESTIONS.get(reason, "Please propose a safer alternative.")
        print(json.dumps({
            "decision": "block",
            "reason": (
                f"Guardrail blocked: {reason}.\n\n"
                f"Command attempted:\n  {command}\n\n"
                f"{suggestion}"
            )
        }))
        sys.exit(2)

    sys.exit(0)


if __name__ == "__main__":
    main()
