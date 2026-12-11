"""FastAPI dependencies: current user and permission checks."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ROLE_PERMISSIONS, decode_access_token, password_fingerprint
from app.models import User

bearer = HTTPBearer(auto_error=False)


def get_current_user_optional(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> User | None:
    if not creds:
        return None
    data = decode_access_token(creds.credentials)
    if not data:
        return None
    user = db.get(User, int(data["sub"]))
    if not user or not user.is_active or data.get("pwf") != password_fingerprint(user.password_hash):
        return None
    return user


def get_current_user(user: User | None = Depends(get_current_user_optional)) -> User:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Authentication required",
                            headers={"WWW-Authenticate": "Bearer"})
    return user


def user_permissions(user: User) -> set[str]:
    perms = {p.code for p in (user.role.permissions or [])}
    return perms or set(ROLE_PERMISSIONS.get(user.role.name, []))


def require(permission: str):
    def checker(user: User = Depends(get_current_user)) -> User:
        if permission not in user_permissions(user):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Missing permission: {permission}")
        return user

    return checker


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
