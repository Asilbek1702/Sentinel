
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.jwt import create_access_token
from app.models.refresh_token import RefreshToken

from sqlalchemy import select

from app.models.user import User


def hash_refresh_token(token: str) -> str:
    """Return SHA-256 hash of a refresh token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_token_pair(
    db: Session,
    user_id: int,
) -> dict:
    """Create and persist a new access/refresh token pair."""

    access_token = create_access_token(user_id)

    refresh_token = secrets.token_urlsafe(48)
    refresh_token_hash = hash_refresh_token(refresh_token)

    expires_at = datetime.now(timezone.utc) + timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )

    token_record = RefreshToken(
        user_id=user_id,
        token_hash=refresh_token_hash,
        expires_at=expires_at,
    )

    try:
        db.add(token_record)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


def rotate_refresh_token(
    db: Session,
    refresh_token: str,
) -> dict:
    """Validate and rotate a refresh token atomically."""

    token_hash = hash_refresh_token(refresh_token)
    now = datetime.now(timezone.utc)

    try:
        token_record = db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )

        if token_record is None:
            raise ValueError("Invalid refresh token")

        if token_record.revoked_at is not None:
            raise ValueError("Refresh token has been revoked")

        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at <= now:
            raise ValueError("Refresh token has expired")

        user = db.scalar(
            select(User).where(User.id == token_record.user_id)
        )

        if user is None or not user.is_active:
            raise ValueError("User account is inactive")

        # Revoke the old token.
        token_record.revoked_at = now

        # Generate a new token pair without committing separately.
        access_token = create_access_token(user.id)
        new_refresh_token = secrets.token_urlsafe(48)

        new_token_record = RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(new_refresh_token),
            expires_at=now + timedelta(
                days=settings.REFRESH_TOKEN_EXPIRE_DAYS
            ),
        )

        db.add(new_token_record)
        db.commit()

        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
        }

    except Exception:
        db.rollback()
        raise


def revoke_refresh_token(db: Session, refresh_token: str) -> None:
    token_hash = hash_refresh_token(refresh_token)

    try:
        token_record = db.scalar(
            select(RefreshToken)
            .where(RefreshToken.token_hash == token_hash)
            .with_for_update()
        )

        if token_record is not None and token_record.revoked_at is None:
            token_record.revoked_at = datetime.now(timezone.utc)

        db.commit()

    except Exception:
        db.rollback()
        raise