import os
from datetime import timedelta
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url
from sqlalchemy.exc import ArgumentError

load_dotenv()

_PLACEHOLDERS = ("[kode-project]", "PasswordKamu123", "[YOUR-PASSWORD]")


def _normalize_database_uri(raw_uri):
    """Normalize DATABASE_URL and reject unreplaced Supabase template placeholders."""
    uri = raw_uri or "sqlite:///event_lari.db"
    if uri.startswith("postgres://"):
        uri = uri.replace("postgres://", "postgresql://", 1)
    if any(token in uri for token in _PLACEHOLDERS):
        raise RuntimeError(
            "DATABASE_URL di .env masih berisi placeholder. "
            "Silakan ganti dengan Connection String Supabase asli Anda."
        )
    return uri


def _build_engine_options(uri):
    """Build SQLAlchemy engine options tailored for PostgreSQL/Supabase connections."""
    if not uri.startswith("postgresql"):
        return {}

    options = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }
    try:
        url = make_url(uri)
        driver = url.get_dialect().driver
    except ArgumentError:
        return options

    connect_args = {}
    # Supabase Transaction Pooler (port 6543) tidak mendukung prepared statements di psycopg v3
    if driver == "psycopg":
        connect_args["prepare_threshold"] = None
    if (
        url.host
        and (url.host.endswith(".supabase.com") or url.host.endswith(".supabase.co"))
        and "sslmode" not in url.query
    ):
        connect_args["sslmode"] = "require"

    if connect_args:
        options["connect_args"] = connect_args
    return options


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-jwt-secret")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=2)

    SQLALCHEMY_DATABASE_URI = _normalize_database_uri(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = _build_engine_options(SQLALCHEMY_DATABASE_URI)