#!/usr/bin/env python3
"""Resets the demo to its starting state."""

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
BASELINE = ROOT / ".demo" / "baseline"
SAMPLE_APP = ROOT / "sample-app"
TASKS_DB = SAMPLE_APP / "tasks.db"

FILES_TO_RESET = [
    ("app.py", SAMPLE_APP / "app.py"),
    ("models.py", SAMPLE_APP / "models.py"),
    ("utils.py", SAMPLE_APP / "utils.py"),
    ("tests/test_app.py", SAMPLE_APP / "tests" / "test_app.py"),
]


def main():
    """Copy baseline files into sample-app and delete tasks.db."""
    for relative, target in FILES_TO_RESET:
        source = BASELINE / relative
        if source.exists():
            shutil.copy2(source, target)

    if TASKS_DB.exists():
        os.remove(TASKS_DB)

    print("Demo reset to starting state.", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
