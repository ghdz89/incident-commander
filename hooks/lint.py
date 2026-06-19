#!/usr/bin/env python3
"""PostToolBatch hook — runs Black and pytest on Python files touched in the batch."""

import json
import os
import subprocess
import sys

SAMPLE_APP = os.path.join(os.path.dirname(__file__), "..", "sample-app")
TEST_FILE = os.path.join(SAMPLE_APP, "tests", "test_app.py")


def extract_python_files(payload: dict) -> set[str]:
    """Pull .py file paths from the batch's tool results."""
    files = set()
    for result in payload.get("tool_results", []):
        tool_name = result.get("tool_name", "")
        tool_input = result.get("tool_input", {})
        if tool_name in ("Edit", "Write", "MultiEdit"):
            fp = tool_input.get("file_path") or tool_input.get("path", "")
            if fp.endswith(".py"):
                files.add(fp)
    return files


def run_black(files: list[str]):
    """Run Black in check mode and print any violations."""
    result = subprocess.run(
        ["python3", "-m", "black", "--check", "--diff"] + files,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("## Black formatting check\n")
        print(result.stdout)
        if result.stderr:
            print(result.stderr)


def run_tests():
    """Run pytest on the test suite and print output if there are failures."""
    if not os.path.exists(TEST_FILE):
        return
    result = subprocess.run(
        ["python3", "-m", "pytest", TEST_FILE, "-v", "--tb=short"],
        capture_output=True,
        text=True,
        cwd=SAMPLE_APP,
    )
    if result.returncode != 0:
        print("## Test failures\n")
        print(result.stdout)
        if result.stderr:
            print(result.stderr)


def main():
    """Run Black and pytest on touched Python files."""
    try:
        payload = json.loads(sys.stdin.read())
    except Exception:
        sys.exit(0)

    files = extract_python_files(payload)
    if not files:
        sys.exit(0)

    existing = [f for f in files if os.path.exists(f)]
    if not existing:
        sys.exit(0)

    run_black(existing)
    run_tests()

    sys.exit(0)


if __name__ == "__main__":
    main()
