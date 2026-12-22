from alembic import context
from backend.app.db import meta, engine

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=meta)
    with context.begin_transaction():
        context.run_migrations()
