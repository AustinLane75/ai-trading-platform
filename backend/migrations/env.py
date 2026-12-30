"""Alembic migration environment: points Alembic at our models and database."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.db import Base
from app.modules.ai import models as _ai_models  # noqa: F401
from app.modules.audit import models as _audit_models  # noqa: F401
from app.modules.auth import models as _auth_models  # noqa: F401 - registers tables
from app.modules.backtest import models as _backtest_models  # noqa: F401
from app.modules.broker import models as _broker_models  # noqa: F401
from app.modules.execution import models as _execution_models  # noqa: F401
from app.modules.market_data import models as _market_models  # noqa: F401
from app.modules.news import models as _news_models  # noqa: F401
from app.modules.risk import models as _risk_models  # noqa: F401
from app.modules.strategies import models as _strategy_models  # noqa: F401
from app.modules.waitlist import models as _waitlist_models  # noqa: F401
from app.modules.watchlists import models as _watchlist_models  # noqa: F401

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url)
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
