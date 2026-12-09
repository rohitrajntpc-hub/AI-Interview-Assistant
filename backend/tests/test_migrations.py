import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core import settings


def test_postgres_persona_migrations(monkeypatch):
    url = make_url(settings.database_url)
    if os.environ.get("INTERVIEW_TEST_POSTGRES") != "1" or url.host not in {"127.0.0.1", "localhost"}:
        pytest.skip("Set INTERVIEW_TEST_POSTGRES=1 to check migrations in an isolated local PostgreSQL schema")
    schema = "interview_migration_" + uuid4().hex
    admin = create_engine(url)
    isolated_url = url.update_query_dict({"options": f"-csearch_path={schema}"})
    engine = create_engine(isolated_url)
    config = Config("alembic.ini")
    monkeypatch.setattr(settings, "database_url", isolated_url.render_as_string(hide_password=False))
    try:
        with admin.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA {schema}"))
        command.upgrade(config, "0005_feedback")
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO users (id,email,password_hash) VALUES ('legacy','legacy@example.com','hash')"))
            connection.execute(text(
                "INSERT INTO user_profiles (user_id,name,voice,language,theme) "
                "VALUES ('legacy','Legacy','','en-US','light')"
            ))
            connection.execute(text(
                "INSERT INTO interviews (id,user_id,role,level,difficulty,duration,status) "
                "VALUES ('legacy','legacy','Python','Entry','Easy',10,'ready')"
            ))
        command.upgrade(config, "head")
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT interviewer_persona_id FROM interviews")) == "maya"
            assert connection.scalar(text("SELECT default_interviewer_persona FROM user_profiles")) == "random"
        command.downgrade(config, "0005_feedback")
        names = {column["name"] for column in inspect(engine).get_columns("interviews")}
        assert "interviewer_persona_id" not in names
        command.upgrade(config, "head")
        command.downgrade(config, "base")
        assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    finally:
        engine.dispose()
        with admin.begin() as connection:
            connection.execute(text(f"DROP SCHEMA IF EXISTS {schema} CASCADE"))
        admin.dispose()
