from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from sqlalchemy import select

from .models import User

passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
DUMMY_HASH = passwords.hash("dummy-user-password-not-a-real-login")


def get_db(request: Request):
    with request.app.state.session_factory() as session:
        yield session


def current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 session=Depends(get_db)):
    unauthorized = HTTPException(401, "Please sign in again", headers={"WWW-Authenticate": "Bearer"})
    if not credentials or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        payload = jwt.decode(
            credentials.credentials, request.app.state.settings.jwt_secret,
            algorithms=["HS256"], audience="relay-api",
            options={"require": ["sub", "exp", "iat", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise unauthorized from None
    user = session.scalar(select(User).where(User.id == payload["sub"]))
    if not user:
        raise unauthorized
    return user


def admin_user(user=Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


def issue_token(user, settings):
    now = datetime.now(UTC)
    return jwt.encode({
        "sub": user.id, "iat": now, "aud": "relay-api",
        "exp": now + timedelta(minutes=settings.token_minutes),
    }, settings.jwt_secret, algorithm="HS256")
