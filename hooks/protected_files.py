#!/usr/bin/env python3
"""PreToolUse hook — blocks edits to protected files and directories."""

import json
import sys

PROTECTED_FILES = [
    "/.env",
    "/.claude/settings.json",
    "/.claude/CLAUDE.md",
]

PROTECTED_DIRS = [
    "/hooks/",
]


def is_protected(file_path: str) -> tuple[bool, str]:
    """Return (blocked, reason) if the file path matches a protected pattern."""
    for pattern in PROTECTED_FILES:
        if file_path.endswith(pattern):
            return True, pattern.lstrip("/")
    for pattern in PROTECTED_DIRS:
        if pattern in file_path:
            return True, pattern.strip("/")
    return False, ""


def main():
    """Read tool payload from stdin and block if the target file is protected."""
    try:
        payload = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    tool_input = payload.get("tool_input", {})
    file_path = tool_input.get("file_path") or tool_input.get("path", "")

    if not file_path:
        sys.exit(0)

    blocked, name = is_protected(file_path)
    if blocked:
        print(json.dumps({
            "decision": "block",
            "reason": f"Protected file guard: {name} cannot be modified.",
        }))
        sys.exit(2)

    sys.exit(0)


if __name__ == "__main__":
    main()
