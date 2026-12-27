from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pwdlib import PasswordHash
from sqlalchemy import select

from app.config import settings
from app.db import DB
from app.models import User
from app.schemas import Token

passwords = PasswordHash.recommended()
bearer = OAuth2PasswordBearer(tokenUrl="/auth/login")
dummy = passwords.hash("dummy hash for missing accounts")


def invalid() -> HTTPException:
    return HTTPException(
        401, "Неверные учётные данные или токен", headers={"WWW-Authenticate": "Bearer"}
    )


def login(db: DB, form: Annotated[OAuth2PasswordRequestForm, Depends()]) -> Token:
    user = db.scalar(select(User).where(User.username == form.username))
    if not passwords.verify(form.password, user.password_hash if user else dummy) or user is None:
        raise invalid()
    cfg = settings()
    expires = datetime.now(UTC) + timedelta(minutes=cfg.token_minutes)
    return Token(
        access_token=jwt.encode(
            {"sub": str(user.id), "exp": expires},
            cfg.jwt_secret.get_secret_value(),
            algorithm="HS256",
        )
    )


def current(db: DB, token: Annotated[str, Depends(bearer)]) -> User:
    try:
        claims = jwt.decode(
            token,
            settings().jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["exp", "sub"]},
        )
        uid = int(claims["sub"])
        if not 0 < uid <= 2147483647:
            raise invalid()
    except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError) as exc:
        raise invalid() from exc
    user = db.get(User, uid)
    if user is None:
        raise invalid()
    return user


Author = Annotated[User, Depends(current)]
