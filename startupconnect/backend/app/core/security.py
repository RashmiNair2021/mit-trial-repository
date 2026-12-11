"""Password hashing, JWT tokens, single-use email tokens, RBAC permissions."""
from __future__ import annotations

import datetime as dt
import hashlib
import secrets

import bcrypt
import jwt

from app.core.config import get_settings

ALGORITHM = "HS256"

# Access-control roles (separate from the *applicant type* in the profile).
ROLE_PERMISSIONS: dict[str, list[str]] = {
    "user": ["profile.manage", "schemes.read"],
    "institution_admin": ["profile.manage", "schemes.read", "analytics.institution"],
    "reviewer": ["profile.manage", "schemes.read", "schemes.manage", "schemes.verify", "sources.manage",
                 "ingestion.run"],
    "admin": ["profile.manage", "schemes.read", "schemes.manage", "schemes.verify", "sources.manage",
              "ingestion.run", "users.manage", "audit.read", "analytics.system", "analytics.institution",
              "settings.manage"],
}
PERMISSION_DESCRIPTIONS = {
    "profile.manage": "Manage own innovation profile, projects, saved items",
    "schemes.read": "Browse published opportunities",
    "schemes.manage": "Create and edit scheme drafts, rules, documents",
    "schemes.verify": "Approve/reject verification requests and publish",
    "sources.manage": "Manage the official source registry",
    "ingestion.run": "Run collectors and upload documents",
    "users.manage": "Manage user accounts and roles",
    "audit.read": "Read administrative audit logs",
    "analytics.system": "View platform-wide analytics and performance",
    "analytics.institution": "View aggregate analytics for own institution",
    "settings.manage": "Change system settings such as ranking weights",
}


def hash_password(password: str) -> str:
    # bcrypt has a 72-byte input limit; pre-hash longer inputs deterministically.
    pw = password.encode("utf-8")
    if len(pw) > 72:
        pw = hashlib.sha256(pw).hexdigest().encode()
    return bcrypt.hashpw(pw, bcrypt.gensalt(rounds=get_settings().bcrypt_rounds)).decode()


def verify_password(password: str, hashed: str) -> bool:
    pw = password.encode("utf-8")
    if len(pw) > 72:
        pw = hashlib.sha256(pw).hexdigest().encode()
    try:
        return bcrypt.checkpw(pw, hashed.encode())
    except ValueError:
        return False


def validate_password_strength(password: str) -> str | None:
    s = get_settings()
    if len(password) < s.password_min_length:
        return f"Password must be at least {s.password_min_length} characters long."
    classes = sum(
        [any(c.islower() for c in password), any(c.isupper() for c in password),
         any(c.isdigit() for c in password), any(not c.isalnum() for c in password)]
    )
    if classes < 3:
        return "Password must mix at least three of: lowercase, uppercase, digits, symbols."
    return None


def password_fingerprint(password_hash: str) -> str:
    """Short digest of the stored hash: tokens issued before a password change stop working."""
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def create_access_token(user_id: int, role: str, password_hash: str) -> str:
    s = get_settings()
    now = dt.datetime.now(dt.timezone.utc)
    payload = {"sub": str(user_id), "role": role, "iat": now, "pwf": password_fingerprint(password_hash),
               "exp": now + dt.timedelta(minutes=s.access_token_minutes), "typ": "access"}
    return jwt.encode(payload, s.secret_key, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        data = jwt.decode(token, get_settings().secret_key, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    return data if data.get("typ") == "access" else None


def new_email_token() -> tuple[str, str]:
    """Returns (raw_token_for_link, sha256_hash_for_storage)."""
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()
