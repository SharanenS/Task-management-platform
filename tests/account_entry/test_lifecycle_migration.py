from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from people.models import Base
from sqlalchemy import create_engine, inspect, text


def test_lifecycle_is_additive_matches_models_and_refuses_history_loss(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[2]
    url = "sqlite:///" + str(tmp_path / "lifecycle.sqlite")
    monkeypatch.setenv("PEOPLE_DATABASE_URL", url)
    cfg = Config(str(root / "services/people/alembic.ini"))
    cfg.set_main_option("script_location", str(root / "services/people/migrations"))
    command.upgrade(cfg, "0004_company_structure")
    engine = create_engine(url)
    with engine.connect() as c:
        before = set(inspect(c).get_table_names())
    command.upgrade(cfg, "head")
    with engine.connect() as c:
        assert compare_metadata(MigrationContext.configure(c), Base.metadata) == []
        assert set(inspect(c).get_table_names()) - before == {
            "employment_cases",
            "employment_events",
        }
    command.downgrade(cfg, "0004_company_structure")
    command.upgrade(cfg, "head")
    with engine.begin() as c:
        c.execute(
            text(
                (
                    "INSERT INTO employment_cases "
                    "(id,issuer,employee_id,kind,state,access_state,version,"
                    "employee_version,reason,created_at) "
                    "VALUES "
                    "('case','issuer','employee','ONBOARDING','OPEN','NONE',1,1,'History',"
                    "'2026-01-01')"
                )
            )
        )
    with pytest.raises(RuntimeError, match="Retained lifecycle history"):
        command.downgrade(cfg, "0004_company_structure")
    with engine.connect() as c:
        assert c.scalar(text("SELECT count(*) FROM employment_cases")) == 1
    engine.dispose()
