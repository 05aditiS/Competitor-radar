import pytest
from sqlalchemy.engine import make_url

from app.core.database import database_connect_args, normalize_database_url


def test_normalize_empty_database_url_raises_clear_error() -> None:
    with pytest.raises(ValueError, match="DATABASE_URL is empty"):
        normalize_database_url("")


def test_normalize_neon_url_for_asyncpg_and_extract_ssl() -> None:
    neon_url = (
        "postgresql://radar:secret@ep-example-pooler.us-east-2.aws.neon.tech/radar"
        "?sslmode=require&channel_binding=require"
    )

    normalized = normalize_database_url(neon_url)

    parsed = make_url(normalized)
    assert parsed.drivername == "postgresql+asyncpg"
    assert parsed.host == "ep-example-pooler.us-east-2.aws.neon.tech"
    assert parsed.query == {}
    assert database_connect_args(neon_url) == {"ssl": "require"}


def test_local_asyncpg_url_is_unchanged() -> None:
    local_url = "postgresql+asyncpg://radar:radar@localhost:5433/radar"

    assert normalize_database_url(local_url) == local_url
    assert database_connect_args(local_url) == {}


def test_postgres_scheme_is_converted_to_asyncpg() -> None:
    url = "postgres://radar:secret@db.example.test/radar"

    normalized = normalize_database_url(url)

    assert normalized == "postgresql+asyncpg://radar:secret@db.example.test/radar"
