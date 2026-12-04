import os

from alembic import context
from jobs.models import Base
from sqlalchemy import create_engine, pool

if context.is_offline_mode():
    context.configure(
        url=os.environ["JOBS_DATABASE_URL"],
        target_metadata=Base.metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(os.environ["JOBS_DATABASE_URL"], poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
