import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.db import SessionLocal
from backend.models import Token, User

hasher = PasswordHasher()
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return hasher.hash(password)


def check_password(password_hash: str, password: str) -> bool:
    try:
        return hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(db: Session, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    db.add(Token(token_hash=hash_token(token), user_id=user_id))
    db.commit()
    return token


def user_from_token(db: Session, token: str) -> User | None:
    row = db.get(Token, hash_token(token))
    return db.get(User, row.user_id) if row else None


def get_db():
    with SessionLocal() as db:
        yield db


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    user = user_from_token(db, credentials.credentials) if credentials else None
    if user is None:
        raise HTTPException(401, "Missing or invalid token")
    return user