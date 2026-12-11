"""Registration, login, email verification and password reset."""
from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.deps import client_ip, get_current_user, user_permissions
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_email_token,
    validate_password_strength,
    verify_password,
)
from app.models import AuthToken, InnovationProfile, Institution, Role, User, utcnow
from app.schemas import ChangePasswordIn, EmailIn, LoginIn, RegisterIn, ResetIn, TokenIn
from app.services.audit import audit
from app.services.notifications.service import get_prefs, send_email

router = APIRouter(prefix="/api/auth", tags=["auth"])
CONSENT_VERSION = "2026-12"


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role.name,
            "permissions": sorted(user_permissions(u)), "email_verified": u.email_verified,
            "institution": {"id": u.institution.id, "name": u.institution.name} if u.institution else None,
            "active_project_id": u.active_project_id, "is_demo": u.is_demo,
            "onboarding_completed": bool(u.profile and u.profile.onboarding_completed),
            "consent": {"privacy_at": u.consent_privacy_at.isoformat() if u.consent_privacy_at else None,
                        "version": u.consent_version, "external_llm": u.consent_external_llm,
                        "institution_analytics": u.consent_institution_analytics}}


def _issue_token(db: Session, user: User, purpose: str, hours: int) -> str:
    raw, h = new_email_token()
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=h,
                     expires_at=utcnow() + dt.timedelta(hours=hours)))
    return raw


def _consume(db: Session, raw: str, purpose: str) -> User:
    t = db.scalar(select(AuthToken).where(AuthToken.token_hash == hash_token(raw), AuthToken.purpose == purpose))
    exp = t.expires_at if t else None
    if exp is not None and exp.tzinfo is None:
        exp = exp.replace(tzinfo=dt.timezone.utc)
    if not t or t.used_at or exp < utcnow():
        raise HTTPException(400, "This link is invalid or has expired")
    t.used_at = utcnow()
    return db.get(User, t.user_id)


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    if not body.privacy_consent:
        raise HTTPException(400, "You must accept the privacy notice to create an account")
    if err := validate_password_strength(body.password):
        raise HTTPException(400, err)
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    inst = db.get(Institution, body.institution_id) if body.institution_id else None
    user = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name.strip(),
                role_id=db.scalar(select(Role.id).where(Role.name == "user")),
                institution_id=inst.id if inst else None, consent_privacy_at=utcnow(),
                consent_version=CONSENT_VERSION,
                consent_institution_analytics=body.institution_analytics_consent and inst is not None)
    db.add(user)
    db.flush()
    db.add(InnovationProfile(user_id=user.id, applicant_type=body.applicant_type,
                             institution_name=(inst.name if inst else body.institution_name),
                             has_institutional_affiliation=True if (inst or body.institution_name) else None))
    get_prefs(db, user.id)
    raw = _issue_token(db, user, "verify_email", get_settings().email_token_hours)
    send_email(db, email, "Verify your StartupConnect account",
               f"Welcome to StartupConnect!\n\nConfirm your email address:\n"
               f"{get_settings().public_base_url}/verify-email?token={raw}\n\nThe link expires in "
               f"{get_settings().email_token_hours} hours.")
    audit(db, user.id, "auth.register", "user", user.id, ip=client_ip(request))
    db.commit()
    return {"user": user_out(user), "access_token": create_access_token(user.id, user.role.name, user.password_hash),
            "token_type": "bearer", "message": "Account created. Check your email to verify your address."}


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        audit(db, user.id if user else None, "auth.login_failed", "user", user.id if user else None,
              {"email_domain": body.email.split("@")[-1]}, ip=client_ip(request))
        db.commit()
        raise HTTPException(401, "Incorrect email or password")
    if not user.is_active:
        raise HTTPException(403, "This account is disabled")
    if get_settings().require_email_verification and not user.email_verified:
        raise HTTPException(403, "Please verify your email address before signing in")
    user.last_login_at = utcnow()
    audit(db, user.id, "auth.login", "user", user.id, ip=client_ip(request))
    db.commit()
    return {"access_token": create_access_token(user.id, user.role.name, user.password_hash), "token_type": "bearer",
            "user": user_out(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.post("/verify-email")
def verify_email(body: TokenIn, db: Session = Depends(get_db)):
    user = _consume(db, body.token, "verify_email")
    user.email_verified = True
    audit(db, user.id, "auth.email_verified", "user", user.id)
    db.commit()
    return {"message": "Email verified"}


@router.post("/resend-verification")
def resend(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.email_verified:
        return {"message": "Already verified"}
    raw = _issue_token(db, user, "verify_email", get_settings().email_token_hours)
    send_email(db, user.email, "Verify your StartupConnect account",
               f"Confirm your email address:\n{get_settings().public_base_url}/verify-email?token={raw}")
    db.commit()
    return {"message": "Verification email sent"}


@router.post("/forgot-password")
def forgot(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user and user.is_active:
        raw = _issue_token(db, user, "reset_password", 1)
        send_email(db, user.email, "Reset your StartupConnect password",
                   f"Reset your password (valid for 1 hour):\n{get_settings().public_base_url}/reset-password?token={raw}"
                   "\n\nIf you did not request this, ignore this email.")
        audit(db, user.id, "auth.password_reset_requested", "user", user.id, ip=client_ip(request))
        db.commit()
    # Same response either way – avoids account enumeration.
    return {"message": "If an account exists for this email, a reset link has been sent."}


@router.post("/reset-password")
def reset(body: ResetIn, db: Session = Depends(get_db)):
    if err := validate_password_strength(body.password):
        raise HTTPException(400, err)
    user = _consume(db, body.token, "reset_password")
    user.password_hash = hash_password(body.password)
    audit(db, user.id, "auth.password_reset", "user", user.id)
    db.commit()
    return {"message": "Password updated. You can now sign in."}


@router.post("/change-password")
def change_password(body: ChangePasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    if err := validate_password_strength(body.new_password):
        raise HTTPException(400, err)
    user.password_hash = hash_password(body.new_password)
    audit(db, user.id, "auth.password_changed", "user", user.id)
    db.commit()
    # Earlier tokens (other browsers/devices) are now invalid; this session gets a fresh one.
    return {"message": "Password changed", "access_token": create_access_token(user.id, user.role.name, user.password_hash),
            "token_type": "bearer"}
