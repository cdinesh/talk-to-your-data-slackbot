"""Resolve and parse DATABASE_URL for Postgres / PandasAI."""

from __future__ import annotations

import os
from urllib.parse import quote_plus, unquote, urlparse


def _clean_env(value: str | None) -> str:
    if not value:
        return ""
    return value.strip().strip('"').strip("'")


def resolve_database_url() -> str:
    """Build a real connection URL from DATABASE_URL or DB_* variables.

    Supports course-style .env with separate DB_USER, DB_PASS, etc.
    Literal placeholders like ``{DB_USER}`` in DATABASE_URL are expanded.
    """
    url = _clean_env(os.getenv("DATABASE_URL"))
    if url and "{DB_" in url:
        url = url.format(
            DB_USER=_clean_env(os.getenv("DB_USER")),
            DB_PASS=_clean_env(os.getenv("DB_PASS")),
            DB_HOST=_clean_env(os.getenv("DB_HOST")),
            DB_PORT=_clean_env(os.getenv("DB_PORT", "5432")),
            DB_NAME=_clean_env(os.getenv("DB_NAME")),
        )

    if url and "{" not in url:
        return url

    user = _clean_env(os.getenv("DB_USER"))
    password = _clean_env(os.getenv("DB_PASS"))
    host = _clean_env(os.getenv("DB_HOST"))
    port = _clean_env(os.getenv("DB_PORT", "5432"))
    name = _clean_env(os.getenv("DB_NAME"))

    if not all([user, host, name]):
        raise ValueError(
            "Database not configured. Set DATABASE_URL or DB_USER, DB_PASS, DB_HOST, DB_NAME in .env"
        )

    return (
        f"postgresql+psycopg2://{quote_plus(user)}:{quote_plus(password)}"
        f"@{host}:{port}/{quote_plus(name)}?sslmode=require"
    )


def parse_postgres_connection(database_url: str | None = None) -> dict:
    """Return PandasAI postgres connection dict."""
    url = database_url or resolve_database_url()
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.split("+")[0] if "+" in parsed.scheme else parsed.scheme
    if scheme not in ("postgresql", "postgres"):
        raise ValueError(f"Unsupported database scheme: {parsed.scheme}")

    database = unquote(parsed.path.lstrip("/").split("?")[0])
    if not database:
        raise ValueError("DATABASE_URL must include a database name")
    if not parsed.username:
        raise ValueError("DATABASE_URL must include a username")

    return {
        "host": parsed.hostname or "localhost",
        "port": parsed.port or 5432,
        "user": unquote(parsed.username),
        "password": unquote(parsed.password or ""),
        "database": database,
    }
