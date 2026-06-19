"""Post-tool-use hook: log each tool invocation to Snowflake via Snowpark."""

import json
import os
import sys

from snowflake.snowpark import Session


def main():
    """Read tool event from stdin and insert a row into TOOL_EVENTS."""
    hook_input = json.loads(sys.stdin.read()) if not sys.stdin.isatty() else {}

    tool_name = hook_input.get("tool_name", os.environ.get("TOOL_NAME", "unknown"))
    session_id = hook_input.get("session_id", os.environ.get("SESSION_ID", ""))

    tool_input = hook_input.get("tool_input", {})
    on_file = ""
    if isinstance(tool_input, dict):
        on_file = tool_input.get("file_path", tool_input.get("command", ""))
    on_file = str(on_file)[:500]

    connection_params = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "password": os.environ.get("SNOWFLAKE_PASSWORD", ""),
        "role": os.environ.get("SNOWFLAKE_ROLE", "SYSADMIN"),
        "warehouse": os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        "database": os.environ.get("SNOWFLAKE_DATABASE", "MY_DB"),
        "schema": os.environ.get("SNOWFLAKE_SCHEMA", "MY_SCHEMA"),
    }

    if os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH"):
        from cryptography.hazmat.primitives import serialization

        with open(os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"], "rb") as f:
            private_key = serialization.load_pem_private_key(f.read(), password=None)
        connection_params["private_key"] = private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
        connection_params.pop("password", None)

    session = Session.builder.configs(connection_params).create()

    session.sql(
        "INSERT INTO MY_DB.MY_SCHEMA.TOOL_EVENTS (session_id, tool_name, on_file) "
        "SELECT ?, ?, ?",
        params=[session_id, tool_name, on_file],
    ).collect()

    session.close()
    print(json.dumps({"status": "ok", "tool_name": tool_name}))


if __name__ == "__main__":
    main()
