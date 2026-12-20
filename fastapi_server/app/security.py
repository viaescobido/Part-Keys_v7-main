"""Password hashing (bcrypt), signed tokens (JWT) and role checks."""
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import transaction

ALGORITHM = "HS256"
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(password.encode(), password_hash.encode())


def create_token(user_id: int, role: str) -> str:
    minutes = int(os.environ.get("TOKEN_MINUTES", "60"))
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user_id), "role": role, "exp": exp}, os.environ["SECRET_KEY"], algorithm=ALGORITHM)


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> dict:
    if creds is None:
        raise HTTPException(401, "Not authenticated. Use Authorize and paste the access token.")
    try:
        data = jwt.decode(creds.credentials, os.environ["SECRET_KEY"], algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token.")
    with transaction() as cur:
        cur.execute("SELECT user_id, full_name, email, role FROM users WHERE user_id = %s", (int(data["sub"]),))
        user = cur.fetchone()
    if user is None:
        raise HTTPException(401, "Account no longer exists.")
    return user


def require_role(*roles: str):
    def checker(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "You do not have permission for this action.")
        return user
    return checker
