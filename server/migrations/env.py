import os

from alembic import context
from sqlalchemy import create_engine

from server.sql_backend import DEFAULT_URL, Base, normalize_url

# alembic runs this file every time it migrates
config = context.config
target_metadata = Base.metadata


# sqlite cant change columns in place so batch mode copies the table over for us
# postgres doesnt need any of that
def run(connection):
    context.configure(connection=connection, target_metadata=target_metadata,
                      render_as_batch=connection.dialect.name == 'sqlite')
    with context.begin_transaction():
        context.run_migrations()


# when the server starts it passes in its own connection
# if you run alembic by hand we just connect using DATABASE_URL instead
connection = config.attributes.get('connection')
if connection is not None:
    run(connection)
else:
    engine = create_engine(normalize_url(os.environ.get('DATABASE_URL', DEFAULT_URL)))
    with engine.connect() as conn:
        run(conn)
    engine.dispose()
