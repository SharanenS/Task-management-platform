from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from project_work.models import Base
from sqlalchemy import create_engine, inspect, text


def test_extension_migration_is_additive_matches_schema_and_refuses_retained_loss(
    tmp_path, monkeypatch
):
    root = Path(__file__).resolve().parents[2]
    url = "sqlite:///" + str(tmp_path / "extensions.sqlite")
    monkeypatch.setenv("PROJECT_WORK_DATABASE_URL", url)
    cfg = Config(str(root / "services/project-work/alembic.ini"))
    cfg.set_main_option("script_location", str(root / "services/project-work/migrations"))
    command.upgrade(cfg, "0008_completion_reviews")
    engine = create_engine(url)
    with engine.connect() as c:
        before = set(inspect(c).get_table_names())
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
    command.downgrade(cfg, "0008_completion_reviews")
    with engine.connect() as c:
        assert set(inspect(c).get_table_names()) == before
    command.upgrade(cfg, "head")
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO task_extension_requests "
                "(id,task_id,assignment_id,request_id,request_hash,assignee_id,"
                "assignee_name,days,reason,status,version,created_at) "
                "VALUES "
                "('retained','task','assignment','request','hash','actor','Name',1,'Reason','PENDING',1,'2026-01-01')"
            )
        )
    with pytest.raises(RuntimeError, match="Retained extension"):
        command.downgrade(cfg, "0008_completion_reviews")
