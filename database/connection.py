from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.config import settings


@lru_cache
def engine():
    cfg = settings()
    return create_engine(
        cfg.database_url,
        pool_pre_ping=True,
        pool_size=cfg.db_pool_size,
        max_overflow=cfg.db_max_overflow,
        pool_timeout=cfg.db_pool_timeout,
        connect_args={"connect_timeout": 5},
    )


def transaction():
    return sessionmaker(engine(), expire_on_commit=False).begin()
