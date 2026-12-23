"""Sign-in endpoints, and the person's data download and deletion. Tokens travel only in
HTTP-only cookies (B11)."""

import ipaddress

from fastapi import APIRouter, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.core.context import ACCESS_COOKIE, CurrentUser, DbSession
from app.core.errors import AppError
from app.core.logging import request_id_var
from app.core.security import ACCESS_TOKEN_MINUTES, REFRESH_TOKEN_DAYS
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.identity import schemas
from app.modules.identity import service as identity

router = APIRouter(tags=["sign-in"])

REFRESH_COOKIE = "refresh_token"
DEVICE_COOKIE = "trusted_device"


def client_ip(request: Request) -> str:
    """The caller's address for request limits. Behind our own proxy (the web app or a
    reverse proxy on a private network) every request arrives from the proxy, so the
    first X-Forwarded-For entry is used; from anywhere else that header is ignored."""
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        is_trusted_proxy = ipaddress.ip_address(peer).is_private or ipaddress.ip_address(peer).is_loopback
    except ValueError:
        is_trusted_proxy = False
    return forwarded if forwarded and is_trusted_proxy else peer


def _cookie(response: Response, name: str, value: str, max_age: int, path: str = "/") -> None:
    response.set_cookie(
        name,
        value,
        max_age=max_age,
        path=path,
        httponly=True,
        samesite="lax",
        secure=get_settings().is_production,
    )


def set_session_cookies(response: Response, tokens: identity.Tokens) -> None:
    _cookie(response, ACCESS_COOKIE, tokens.access, ACCESS_TOKEN_MINUTES * 60)
    _cookie(response, REFRESH_COOKIE, tokens.refresh, REFRESH_TOKEN_DAYS * 86400, path="/api/v1/auth")


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")


@router.post("/auth/otp/request", response_model=schemas.CodeSent, status_code=202)
def request_code(body: schemas.CodeRequest, request: Request, session: DbSession) -> schemas.CodeSent:
    identity.request_code(session, body.mobile, body.purpose, client_ip(request))
    return schemas.CodeSent()


@router.post("/auth/otp/verify", response_model=schemas.LoginResult)
def verify_code(body: schemas.CodeLogin, response: Response, session: DbSession) -> schemas.LoginResult:
    """AUTH-1: sign in with a one-time code (members, trainers, personal accounts)."""
    user_id = identity.login_with_code(session, body.mobile, body.code)
    set_session_cookies(response, identity.start_session(session, user_id))
    return schemas.LoginResult(signed_in=True)


@router.post("/auth/login", response_model=schemas.LoginResult)
def password_login(
    body: schemas.PasswordLogin, request: Request, response: Response, session: DbSession
) -> schemas.LoginResult:
    """AUTH-2: owners and front desk. A new device also needs a one-time code."""
    outcome = identity.login_with_password(
        session, body.mobile, body.password, request.cookies.get(DEVICE_COOKIE), client_ip(request)
    )
    if outcome.needs_second_factor or outcome.user_id is None:
        return schemas.LoginResult(signed_in=False, second_factor_required=True)
    set_session_cookies(response, identity.start_session(session, outcome.user_id))
    return schemas.LoginResult(signed_in=True)


@router.post("/auth/login/second-factor", response_model=schemas.LoginResult)
def second_factor(body: schemas.CodeLogin, response: Response, session: DbSession) -> schemas.LoginResult:
    user_id, device_token = identity.complete_second_factor(session, body.mobile, body.code)
    set_session_cookies(response, identity.start_session(session, user_id))
    _cookie(response, DEVICE_COOKIE, device_token, 180 * 86400)
    return schemas.LoginResult(signed_in=True)


@router.post("/auth/signup", response_model=schemas.LoginResult)
def sign_up(body: schemas.SignUp, response: Response, session: DbSession) -> schemas.LoginResult:
    """USR-9: a free account with no gym."""
    user_id = identity.sign_up(
        session,
        raw_mobile=body.mobile,
        code=body.code,
        name=body.name,
        date_of_birth=body.date_of_birth,
        accepted_notice=body.accepted_notice,
        parent_name=body.parent_name,
        allow_promotions=body.allow_promotions,
    )
    set_session_cookies(response, identity.start_session(session, user_id))
    return schemas.LoginResult(signed_in=True)


@router.post("/auth/password/reset", response_model=schemas.LoginResult)
def reset_password(body: schemas.PasswordReset, session: DbSession) -> schemas.LoginResult:
    identity.reset_password(session, body.mobile, body.code, body.new_password)
    return schemas.LoginResult(signed_in=False)


@router.post("/auth/refresh", response_model=schemas.LoginResult, responses={401: {}})
def refresh(request: Request, response: Response, session: DbSession) -> schemas.LoginResult | JSONResponse:
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise AppError("not_signed_in", "Please sign in again.", 401)
    tokens = identity.refresh_session(session, token)
    if tokens is None:
        # A stolen refresh token: every session was ended; the transaction must commit.
        failed = JSONResponse(
            {
                "code": "not_signed_in",
                "message": "Please sign in again.",
                "field": None,
                "request_id": request_id_var.get(),
            },
            status_code=401,
        )
        clear_session_cookies(failed)
        return failed
    set_session_cookies(response, tokens)
    return schemas.LoginResult(signed_in=True)


@router.post("/auth/logout", response_model=schemas.LoginResult)
def logout(user: CurrentUser, response: Response) -> schemas.LoginResult:
    identity.end_session(user.session, user.user_id, user.session_id)
    clear_session_cookies(response)
    return schemas.LoginResult(signed_in=False)


@router.post("/auth/logout-all", response_model=schemas.LoginResult)
def logout_all(user: CurrentUser, response: Response) -> schemas.LoginResult:
    identity.end_all_sessions(user.session, user.user_id)
    clear_session_cookies(response)
    return schemas.LoginResult(signed_in=False)


@router.get("/me", response_model=schemas.Me)
def me(user: CurrentUser) -> schemas.Me:
    account = identity.get_user(user.session, user.user_id)
    settings = get_settings()
    return schemas.Me(
        user_id=account.id,
        name=account.name,
        mobile=account.mobile,
        date_of_birth=account.date_of_birth,
        email=account.email,
        is_platform_admin=account.is_platform_admin,
        is_exercise_reviewer=account.is_exercise_reviewer,
        consents=sorted(identity.active_consents(user.session, user.user_id)),
        gyms=[schemas.GymMembership(**g) for g in gyms.gyms_for_user(user.session, user.user_id)],
        features={
            "online_payments": settings.FEATURE_ONLINE_PAYMENTS,
            "autopay": settings.FEATURE_AUTOPAY,
            "sms_fallback": settings.FEATURE_SMS_FALLBACK,
            "trainer_fees": settings.FEATURE_TRAINER_FEES,
            "diet_plans": settings.FEATURE_DIET_PLANS,
            "rfid": settings.FEATURE_RFID,
        },
    )


@router.get(
    "/me/data",
    response_class=JSONResponse,
    responses={200: {"content": {"application/json": {}}, "description": "The person's data as a file"}},
)
def download_my_data(user: CurrentUser) -> JSONResponse:
    """USR-15, Part A "Privacy": everything kept about the person, as a JSON file."""
    data = identity.export_personal_data(user.session, user.user_id)
    return JSONResponse(
        jsonable_encoder(data),
        headers={"Content-Disposition": 'attachment; filename="my-gym-app-data.json"', "Cache-Control": "no-store"},
    )


@router.post("/me/delete/send-code", response_model=schemas.CodeSent, status_code=202)
def send_deletion_code(request: Request, user: CurrentUser) -> schemas.CodeSent:
    """A fresh code to the person's own number before the account is deleted."""
    identity.send_deletion_code(user.session, user.user_id, client_ip(request))
    return schemas.CodeSent()


@router.post("/me/delete", response_model=schemas.LoginResult)
def delete_my_account(body: schemas.DeleteAccount, user: CurrentUser, response: Response) -> schemas.LoginResult:
    """Part A "Privacy": erase the account; the gym keeps what tax law needs."""
    identity.delete_account(user.session, user.user_id, body.code)
    clear_session_cookies(response)
    return schemas.LoginResult(signed_in=False)


@router.put("/me/consents/location", status_code=204)
def set_location_consent(body: schemas.ConsentIn, user: CurrentUser) -> None:
    """ATT-16: give or withdraw consent to read location when the app opens."""
    identity.set_location_consent(user.session, user.user_id, body.is_given)
