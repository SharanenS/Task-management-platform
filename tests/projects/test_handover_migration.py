from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from project_work.models import Base
from sqlalchemy import create_engine, inspect, text


def test_handover_additive_schema_and_retained_history_guard(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    url = "sqlite:///" + str(tmp_path / "handover.sqlite")
    monkeypatch.setenv("PROJECT_WORK_DATABASE_URL", url)
    cfg = Config(str(root / "services/project-work/alembic.ini"))
    cfg.set_main_option("script_location", str(root / "services/project-work/migrations"))
    command.upgrade(cfg, "0010_coordination_responses")
    engine = create_engine(url)
    with engine.connect() as c:
        before = set(inspect(c).get_table_names())
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        assert set(inspect(c).get_table_names()) - before == {"project_ownership_changes"}
    command.downgrade(cfg, "0010_coordination_responses")
    command.upgrade(cfg, "head")
    with engine.begin() as c:
        c.execute(
            text(
                (
                    "INSERT INTO project_ownership_changes "
                    "(id,issuer,project_id,request_id,request_hash,actor_id,"
                    "previous_owner_id,previous_owner_name,owner_id,owner_name,reason,"
                    "project_version,created_at) "
                    "VALUES "
                    "('id','issuer','project','request','hash','actor','old','Previous',"
                    "'next','Next','History',2,'2026-01-01')"
                )
            )
        )
    with pytest.raises(RuntimeError, match="Retained lifecycle history"):
        command.downgrade(cfg, "0010_coordination_responses")
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM project_ownership_changes")) == 1
    engine.dispose()
