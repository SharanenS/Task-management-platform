from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from project_work.models import Base
from sqlalchemy import create_engine, inspect, text


def test_response_schema_is_additive_and_retained_history_blocks_downgrade(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    url = "sqlite:///" + str(tmp_path / "responses.sqlite")
    monkeypatch.setenv("PROJECT_WORK_DATABASE_URL", url)
    cfg = Config(str(root / "services/project-work/alembic.ini"))
    cfg.set_main_option("script_location", str(root / "services/project-work/migrations"))
    command.upgrade(cfg, "0009_task_extensions")
    engine = create_engine(url)
    with engine.connect() as c:
        before = set(inspect(c).get_table_names())
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        assert set(inspect(c).get_table_names()) - before == {
            "coordination_responses",
            "project_ownership_changes",
        }
    command.downgrade(cfg, "0009_task_extensions")
    command.upgrade(cfg, "head")
    with engine.begin() as c:
        c.execute(
            text(
                "INSERT INTO coordination_responses "
                "(id,recipient_id,action,request_id,request_hash,payload,created_at) "
                "VALUES ('id','recipient','RESPOND','request','hash','{}','2026-01-01')"
            )
        )
    with pytest.raises(RuntimeError, match="Retained coordination responses"):
        command.downgrade(cfg, "0009_task_extensions")
