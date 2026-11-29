from functools import lru_cache
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from core.config import settings


@lru_cache
def engine():
    return create_engine(settings().database_url, pool_pre_ping=True, connect_args={"connect_timeout": 5})


def transaction():
    return sessionmaker(engine(), expire_on_commit=False).begin()
