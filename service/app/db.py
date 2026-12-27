from collections.abc import Iterator
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import settings


@lru_cache
def engine() -> Engine:
    return create_engine(settings().url, pool_pre_ping=True, pool_timeout=4)


def session() -> Iterator[Session]:
    with Session(engine()) as db:
        yield db


DB = Annotated[Session, Depends(session)]
