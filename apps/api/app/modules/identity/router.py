"""Sign-in endpoints, and the person's data download and deletion. Tokens travel only in
HTTP-only cookies (B11)."""

from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Header, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, RedirectResponse

from app.core.context import ACCESS_COOKIE, CurrentUser, DbSession, client_ip
from app.core.errors import AppError
from app.core.features import features_for
from app.core.logging import request_id_var
from app.core.security import ACCESS_TOKEN_MINUTES, REFRESH_TOKEN_DAYS
from app.core.settings import get_settings
from app.modules.gyms import service as gyms
from app.modules.identity import google_sign_in, rules, schemas
from app.modules.identity import service as identity

router = APIRouter(tags=["sign-in"])

REFRESH_COOKIE = "refresh_token"
DEVICE_COOKIE = "trusted_device"
GOOGLE_FLOW_COOKIE = "google_flow"
GOOGLE_LINK_COOKIE = "google_link"
GOOGLE_COOKIE_PATH = "/api/v1/auth"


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
    identity.request_code(session, body.mobile, body.purpose, client_ip(request), body.date_of_birth)
    return schemas.CodeSent()


@router.post("/auth/otp/verify", response_model=schemas.LoginResult)
def verify_code(
    body: schemas.CodeLogin, request: Request, response: Response, session: DbSession
) -> schemas.LoginResult:
    """AUTH-1: sign in with a one-time code (members, trainers, personal accounts)."""
    user_id = identity.login_with_code(session, body.mobile, body.code)
    _link_waiting_google(session, user_id, request, response)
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
def sign_up(body: schemas.SignUp, request: Request, response: Response, session: DbSession) -> schemas.LoginResult:
    """USR-9: a free account with no gym. Under 18, a parent agrees first."""
    user_id = identity.sign_up(
        session,
        raw_mobile=body.mobile,
        code=body.code,
        name=body.name,
        date_of_birth=body.date_of_birth,
        accepted_notice=body.accepted_notice,
        raw_parent_mobile=body.parent_mobile,
        allow_promotions=body.allow_promotions,
    )
    if user_id is None:
        return schemas.LoginResult(signed_in=False, is_waiting_for_parent=True)
    _link_waiting_google(session, user_id, request, response)
    set_session_cookies(response, identity.start_session(session, user_id))
    return schemas.LoginResult(signed_in=True)


@router.post("/parent-consent/open", response_model=schemas.ParentAsked)
def open_parent_link(body: schemas.ParentLink, session: DbSession) -> schemas.ParentAsked:
    """Part A "Privacy": what the link on a parent's phone asks. 410 once it has expired."""
    child_name, has_agreed = identity.open_parent_link(session, body.token)
    return schemas.ParentAsked(child_name=child_name, has_agreed=has_agreed)


@router.post("/parent-consent/agree", status_code=204)
def agree_as_parent(body: schemas.ParentAgrees, session: DbSession) -> None:
    """Part A "Privacy": a parent agrees for their child."""
    identity.agree_as_parent(session, body.token, name=body.name, date_of_birth=body.date_of_birth)


@router.post("/parent-consent/withdraw", status_code=204)
def take_back_as_parent(body: schemas.ParentLink, session: DbSession) -> None:
    """Part A "Privacy": a parent takes their consent back, which closes the child's account."""
    identity.take_back_as_parent(session, body.token)


def _link_waiting_google(session: DbSession, user_id: UUID, request: Request, response: Response) -> None:
    """AUTH-7: the number is proven, so a Google account waiting from this browser is linked."""
    waiting = request.cookies.get(GOOGLE_LINK_COOKIE)
    if waiting:
        google_sign_in.link_pending(session, user_id, waiting)
        response.delete_cookie(GOOGLE_LINK_COOKIE, path=GOOGLE_COOKIE_PATH)


@router.get("/auth/google", response_model=schemas.GoogleStatus)
def google_status(request: Request) -> schemas.GoogleStatus:
    """AUTH-7: whether to offer "Continue with Google", and who is waiting to be linked."""
    waiting = google_sign_in.pending(request.cookies.get(GOOGLE_LINK_COOKIE))
    return schemas.GoogleStatus(
        is_available=google_sign_in.is_available(),
        is_waiting=waiting is not None,
        pending_email=waiting["email"] if waiting else None,
        pending_name=waiting["name"] if waiting else None,
    )


@router.get("/auth/google/start", response_class=RedirectResponse, status_code=302)
def google_start(next: str | None = None) -> RedirectResponse:
    """AUTH-7: send the browser to Google. 404 when Google sign-in is off."""
    started = google_sign_in.start(next)
    redirect = RedirectResponse(started.url, status_code=302)
    _cookie(redirect, GOOGLE_FLOW_COOKIE, started.flow_cookie, rules.GOOGLE_FLOW_SECONDS, path=GOOGLE_COOKIE_PATH)
    return redirect


@router.get("/auth/google/callback", response_class=RedirectResponse, status_code=302)
def google_callback(
    request: Request,
    session: DbSession,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    """AUTH-7: Google sends the browser back here. Always answers with a redirect to the sign-in
    screen, with `google=` naming what happened: signed_in, confirm, failed, cancelled or
    password_required."""
    outcome = (
        google_sign_in.GoogleOutcome(problem="cancelled")
        if error
        else google_sign_in.finish(session, code=code, state=state, flow_cookie=request.cookies.get(GOOGLE_FLOW_COOKIE))
    )
    # The sign-in screen sends the person on, as after any sign-in: to `next`, or the home
    # for their roles, which only the web app knows.
    query = {"google": "signed_in" if outcome.user_id else outcome.problem or "confirm"}
    if outcome.next_path:
        query["next"] = outcome.next_path
    redirect = RedirectResponse(f"/login?{urlencode(query)}", status_code=302)
    if outcome.user_id is not None:
        set_session_cookies(redirect, identity.start_session(session, outcome.user_id))
    elif outcome.link_cookie:
        _cookie(redirect, GOOGLE_LINK_COOKIE, outcome.link_cookie, rules.GOOGLE_FLOW_SECONDS, GOOGLE_COOKIE_PATH)
    redirect.delete_cookie(GOOGLE_FLOW_COOKIE, path=GOOGLE_COOKIE_PATH)
    return redirect


@router.put("/me/push-token", status_code=204)
def set_push_token(body: schemas.PushToken, user: CurrentUser) -> None:
    """MSG-8: the phone app says where its notifications go, or null to turn them off."""
    identity.set_push_token(user.session, user.session_id, body.token)


@router.delete("/me/google", status_code=204)
def unlink_google(user: CurrentUser) -> None:
    """AUTH-7: stop signing in with Google; the number and code still work."""
    google_sign_in.unlink(user.session, user.user_id)


@router.post("/auth/password/reset", response_model=schemas.LoginResult)
def reset_password(body: schemas.PasswordReset, session: DbSession) -> schemas.LoginResult:
    identity.reset_password(session, body.mobile, body.code, body.new_password)
    return schemas.LoginResult(signed_in=False)


@router.post("/auth/refresh", response_model=schemas.LoginResult, responses={401: {}})
def refresh(
    request: Request,
    response: Response,
    session: DbSession,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", min_length=8, max_length=100)] = None,
) -> schemas.LoginResult | JSONResponse:
    """Renew the session. Sending the same Idempotency-Key again after a lost answer is safe."""
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise AppError("not_signed_in", "Please sign in again.", 401)
    tokens = identity.refresh_session(session, token, idempotency_key)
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
    return schemas.Me(
        user_id=account.id,
        name=account.name,
        mobile=account.mobile,
        date_of_birth=account.date_of_birth,
        email=account.email,
        has_google=account.google_subject is not None,
        is_platform_admin=account.is_platform_admin,
        is_exercise_reviewer=account.is_exercise_reviewer,
        consents=sorted(identity.active_consents(user.session, user.user_id)),
        gyms=[
            schemas.GymMembership(**g, features=features_for(g["gym_id"]))
            for g in gyms.gyms_for_user(user.session, user.user_id)
        ],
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
