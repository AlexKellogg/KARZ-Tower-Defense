from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

# migrations are how we change the database without wiping everyones data
# each file in migrations versions is one change and alembic runs them in order
MIGRATIONS = Path(__file__).parent/'migrations'
BASELINE = '0001'


# sets alembic up in code so we dont need an alembic ini file to run it
# if we already have a connection we hand it over so everything runs in the same transaction
def alembic_config(connection=None):
    config = Config()
    config.set_main_option('script_location', str(MIGRATIONS))
    if connection is not None:
        config.attributes['connection'] = connection
    return config


# runs every time the server starts and brings the database up to the newest version
# databases from before we had migrations already have tables but no version number
# so we mark those as version 0001 first and then upgrade from there instead of trying to make the tables again
def upgrade_database(engine):
    with engine.begin() as connection:
        tables = set(inspect(connection).get_table_names())
        config = alembic_config(connection)
        if 'accounts' in tables and 'alembic_version' not in tables:
            command.stamp(config, BASELINE)
        command.upgrade(config, 'head')


# tells you which migration the database is on right now
# None means migrations never ran on it
def current_revision(engine):
    with engine.connect() as connection:
        if 'alembic_version' not in inspect(connection).get_table_names():
            return None
        return connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar()
