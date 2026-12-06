"""Decides, before any API request runs, who may make it.

Anything not listed here is for admins only, so a new route is closed until someone chooses
otherwise. External API-key routes (/api/external/*) are checked separately by API key.
"""
import re
from urllib.parse import urlsplit

from fastapi import Request
from fastapi.responses import JSONResponse

from .accounts import ADMINS_ONLY, AuthError, User

COOKIE = "subs_session"
LEGACY_COOKIE = "zilcho_session"
DEVICE_COOKIE = "subs_device"
SUPER_ONLY = "Only the super admin can change this, because password links depend on it."
SIGN_IN = "Sign in to continue."
CHOOSE = "Choose a new password to continue."
OTHER_SITE = "Request must come from this web interface origin"

_OPEN = r"""
GET /api/health
GET /api/about
GET /api/session
GET /api/auth/state
POST /api/auth/(setup|sign-in|code|sign-out|forgot|reset)
POST /api/(login|logout)
"""

_USER = r"""
(GET|PUT) /api/me
POST /api/me/(password|sign-out-others)
POST /api/me/codes/(start|confirm|off|backup)
GET /api/(state|hardware|browse|folders|coverage|quality)
GET /api/state/audit
GET /api/coverage/inside
GET /api/music/browse
GET /api/library/(search|folders)
GET /api/jobs/archived
GET /api/jobs/[^/]+/(quality|subtitles/[^/]+|download/[^/]+)
GET /api/lyrics/[^/]+/file/[^/]+
POST /api/(jobs|jobs/batch|lyrics|lyrics/batch|subtitles|embedded/check)
POST /api/library/folders/(queue|words)
POST /api/instrumental
POST /api/coverage/(generate|inside)
POST /api/jobs/(cleanup|selection)
POST /api/jobs/[^/]+/(cancel|retry|archive|unarchive|remove|subtitles/[^/]+)
POST /api/lyrics/[^/]+
POST /api/audit/batch
"""


def _rules(text: str) -> list[tuple[re.Pattern, re.Pattern]]:
    out = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if line:
            method, path = line.split(" ", 1)
            out.append((re.compile(method), re.compile(path, re.ASCII)))
    return out


_LEVELS = (("open", _rules(_OPEN)), ("user", _rules(_USER)))


def level_for(method: str, path: str) -> str:
    """'open', 'user' or 'admin'."""
    for level, rules in _LEVELS:
        if any(m.fullmatch(method) and p.fullmatch(path) for m, p in rules):
            return level
    return "admin"


def token_of(request: Request) -> str:
    return request.cookies.get(COOKIE, "") or request.cookies.get(LEGACY_COOKIE, "")


def require_super(request: Request) -> None:
    if request.state.user.role != "super":
        raise AuthError(SUPER_ONLY, 403)


def authenticate(request: Request) -> User | None:
    accounts = getattr(request.app.state, "accounts", None)
    if accounts is not None:
        user = accounts.user_for(token_of(request))
        if user is not None:
            return user
    # Legacy test-fixture single-password session (only enabled when create_app received password=...)
    legacy = getattr(request.app.state, "legacy_session_user", None)
    if legacy is not None:
        return legacy(request)
    return None


def client_address(request: Request) -> str:
    given = request.headers.get("cf-connecting-ip", "").strip()[:64]
    return given or (request.client.host if request.client else "unknown")


def is_https(request: Request) -> bool:
    ahead = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return (ahead or request.url.scheme) == "https"


def same_origin(request: Request) -> bool:
    """Verify state-changing requests come from this web interface origin."""
    origin = request.headers.get("origin")
    if origin is None:
        site = request.headers.get("sec-fetch-site", "")
        if site in ("same-origin", "none"):
            return True
        return False
    base = str(request.base_url).rstrip("/")
    if origin == base:
        return True
    try:
        found = urlsplit(origin).netloc.lower()
        saved = urlsplit(request.app.state.store.get_meta("web_address") or "").netloc.lower()
    except ValueError:
        return False
    return bool(found) and (found == request.headers.get("host", "").lower() or (bool(saved) and found == saved))


def refuse(status: int, detail: str, reason: str = "") -> JSONResponse:
    body = {"detail": detail, **({"reason": reason} if reason else {})}
    return JSONResponse(body, status_code=status)


def check_request(request: Request) -> JSONResponse | None:
    path = request.scope["path"]
    method = request.method
    level = level_for(method, path)
    if level == "open":
        return None
    user = authenticate(request)
    if user is None:
        accounts = getattr(request.app.state, "accounts", None)
        reason = "setup" if (accounts and accounts.setup_needed()) else "signed-out"
        return refuse(401, SIGN_IN, reason)
    if user.must_change and (method, path) != ("POST", "/api/me/password"):
        return refuse(403, CHOOSE, "change-password")
    if level == "admin" and not user.is_admin:
        return refuse(403, ADMINS_ONLY)
    request.state.user = user
    return None
