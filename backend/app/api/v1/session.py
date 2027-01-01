"""Browser sessions.

Same credentials and token rotation as /auth, but the refresh token travels
only in an HttpOnly cookie, so scripts on the page can never read it.
"""

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.schemas.auth import AccessTokenResponse, UserLogin
from app.services.auth_service import login_user
from app.services.token_service import (
    revoke_refresh_token,
    rotate_refresh_token,
)


REFRESH_COOKIE = "sentinel_refresh"
COOKIE_PATH = "/api/v1/auth/session"

router = APIRouter(
    prefix="/auth/session",
    tags=["Authentication"],
)


def _start_session(response: Response, tokens: dict) -> dict:
    response.set_cookie(
        REFRESH_COOKIE,
        tokens["refresh_token"],
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60,
        path=COOKIE_PATH,
        httponly=True,
        # Not sent with requests from other sites, which prevents CSRF.
        samesite="strict",
        secure=not settings.DEBUG,
    )
    response.headers["Cache-Control"] = "no-store"
    return {"access_token": tokens["access_token"]}


@router.post(
    "",
    response_model=AccessTokenResponse,
)
def create_session(
    user_data: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    try:
        tokens = login_user(
            db=db,
            email=str(user_data.email),
            password=user_data.password,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error

    return _start_session(response, tokens)


@router.post(
    "/refresh",
    response_model=AccessTokenResponse,
)
def refresh_session(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(
        default=None, alias=REFRESH_COOKIE, max_length=256
    ),
):
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active session",
        )

    try:
        tokens = rotate_refresh_token(db=db, refresh_token=refresh_token)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
        ) from error

    return _start_session(response, tokens)


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
)
def end_session(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(
        default=None, alias=REFRESH_COOKIE, max_length=256
    ),
):
    if refresh_token:
        revoke_refresh_token(db, refresh_token)

    response.delete_cookie(
        REFRESH_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        secure=not settings.DEBUG,
    )
