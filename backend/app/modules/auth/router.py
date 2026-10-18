from fastapi import APIRouter, Cookie, Depends, Header, Request, Response
from pymongo.database import Database

from app.core.config import get_settings
from app.core.exceptions import forbidden
from app.database.connection import get_db
from app.modules.auth import service
from app.modules.auth.schemas import LoginIn, RegisterIn
from app.shared import rate_limit
from app.shared.responses import envelope

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE = "documind_refresh"
COOKIE_PATH = "/api/v1/auth"


def require_csrf_header(x_requested_with: str | None = Header(default=None)) -> None:
    # A custom header forces a CORS preflight, which only the configured origin passes.
    if x_requested_with != "documind":
        raise forbidden("Missing X-Requested-With header")


def _set_refresh_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        httponly=True,
        secure=s.app_env == "production",
        samesite="lax",
        max_age=s.refresh_token_days * 86400,
        path=COOKIE_PATH,
    )


def _token_body(access: str) -> dict:
    return {
        "accessToken": access,
        "tokenType": "bearer",
        "expiresIn": get_settings().jwt_access_minutes * 60,
    }


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Database = Depends(get_db)):
    rate_limit.hit(db, f"register:ip:{_client_ip(request)}", limit=20, window_seconds=3600)
    return envelope(request, service.public_user(service.register(db, body)))


def _client_ip(request: Request) -> str:
    # shortcut: uses the direct peer address; behind a reverse proxy, read its trusted forwarded header instead.
    return request.client.host if request.client else "unknown"


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Database = Depends(get_db)):
    # Per-account limit stops password guessing on one user; per-IP limit stops spraying many accounts.
    rate_limit.hit(db, f"login:email:{body.email.lower()}", limit=10, window_seconds=900)
    rate_limit.hit(db, f"login:ip:{_client_ip(request)}", limit=50, window_seconds=900)
    access, refresh = service.login(db, body)
    _set_refresh_cookie(response, refresh)
    return envelope(request, _token_body(access))


@router.post("/refresh", dependencies=[Depends(require_csrf_header)])
def refresh(
    request: Request,
    response: Response,
    db: Database = Depends(get_db),
    documind_refresh: str | None = Cookie(default=None),
):
    access, new_refresh = service.refresh(db, documind_refresh)
    _set_refresh_cookie(response, new_refresh)
    return envelope(request, _token_body(access))


@router.post("/logout", status_code=204, dependencies=[Depends(require_csrf_header)])
def logout(db: Database = Depends(get_db), documind_refresh: str | None = Cookie(default=None)):
    service.logout(db, documind_refresh)
    resp = Response(status_code=204)
    resp.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)
    return resp
