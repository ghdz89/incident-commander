-- Snowflake Setup
-- Run this in a Snowflake worksheet.

CREATE DATABASE IF NOT EXISTS my_db;
CREATE SCHEMA IF NOT EXISTS my_db.my_schema;

CREATE TABLE IF NOT EXISTS my_db.my_schema.TOOL_EVENTS (
    id         NUMBER        AUTOINCREMENT PRIMARY KEY,
    logged_at  TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    session_id VARCHAR(64),
    tool_name  VARCHAR(64),
    on_file    VARCHAR(500)
);
