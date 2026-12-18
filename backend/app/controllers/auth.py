from fastapi import APIRouter, Cookie, Depends, Header, Response

from app.auth.dependencies import Principal, current_principal
from app.auth.service import AuthService, TokenBundle
from app.controllers.deps import service
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import utcnow
from app.schemas import schemas as s

router = APIRouter(prefix="/auth", tags=["Authentication"])
auth_service = service(AuthService)


def _set_cookies(response: Response, bundle: TokenBundle) -> None:
    cfg = get_settings()
    age = cfg.REFRESH_TOKEN_DAYS * 86400
    response.set_cookie("refresh_token", bundle.refresh_token, max_age=age, httponly=True,
                        secure=cfg.COOKIE_SECURE, samesite="strict", path=f"{cfg.API_PREFIX}/auth")
    response.set_cookie("csrf_token", bundle.csrf_token, max_age=age, httponly=False,
                        secure=cfg.COOKIE_SECURE, samesite="strict", path="/")


def _clear_cookies(response: Response) -> None:
    response.delete_cookie("refresh_token", path=f"{get_settings().API_PREFIX}/auth")
    response.delete_cookie("csrf_token", path="/")


def _signed_in(response: Response, result: TokenBundle | str) -> s.TokenOut:
    if isinstance(result, str):
        return s.TokenOut(mfa_required=True, mfa_token=result)
    _set_cookies(response, result)
    return s.TokenOut(access_token=result.access_token,
                      user=s.ProfileOut.model_validate(result.user))


@router.post("/register", response_model=s.Message, status_code=201)
def register(body: s.RegisterIn, auth: AuthService = Depends(auth_service)):
    auth.register(body.full_name, body.email, body.phone, body.password)
    return {"message": "Check your email for a verification code"}


@router.post("/verify-email", response_model=s.Message)
def verify_email(body: s.VerifyIn, auth: AuthService = Depends(auth_service)):
    auth.verify_email(body.email, body.code)
    return {"message": "Email verified. You can now sign in."}


@router.post("/resend-code", response_model=s.Message)
def resend(body: s.EmailIn, auth: AuthService = Depends(auth_service)):
    auth.resend_verification(body.email)
    return {"message": "If verification is pending, a new code has been sent"}


@router.post("/login", response_model=s.TokenOut)
def login(body: s.LoginIn, response: Response, auth: AuthService = Depends(auth_service)):
    return _signed_in(response, auth.login(body.email, body.password))


@router.post("/login/2fa", response_model=s.TokenOut)
def login_2fa(body: s.MfaIn, response: Response, auth: AuthService = Depends(auth_service)):
    return _signed_in(response, auth.login_second_factor(body.mfa_token, body.code))


@router.post("/refresh", response_model=s.TokenOut)
def refresh(response: Response, auth: AuthService = Depends(auth_service),
            refresh_token: str | None = Cookie(default=None),
            csrf_token: str | None = Cookie(default=None),
            x_csrf_token: str | None = Header(default=None)):
    return _signed_in(response, auth.refresh(refresh_token, csrf_token, x_csrf_token))


@router.post("/logout", response_model=s.Message)
def logout(response: Response, principal: Principal = Depends(current_principal),
           auth: AuthService = Depends(auth_service)):
    auth.logout(principal.user, principal.session_id)
    _clear_cookies(response)
    return {"message": "Signed out"}


@router.post("/forgot-password", response_model=s.Message)
def forgot(body: s.EmailIn, auth: AuthService = Depends(auth_service)):
    auth.forgot_password(body.email)
    return {"message": "If that email is registered, a reset code has been sent"}


@router.post("/reset-password", response_model=s.Message)
def reset(body: s.ResetIn, auth: AuthService = Depends(auth_service)):
    auth.reset_password(body.email, body.code, body.new_password)
    return {"message": "Password updated. Please sign in."}


@router.post("/change-password", response_model=s.Message)
def change_password(body: s.ChangePasswordIn,
                    principal: Principal = Depends(current_principal),
                    auth: AuthService = Depends(auth_service)):
    # the principal comes from a different DB session, so reload the user in this one
    user = auth.users.require(principal.user.id)
    auth.change_password(user, principal.session_id, body.current_password, body.new_password)
    return {"message": "Password changed. Other devices were signed out."}


@router.post("/2fa/setup")
def setup_2fa(principal: Principal = Depends(current_principal),
              auth: AuthService = Depends(auth_service)) -> dict[str, str]:
    return auth.setup_totp(auth.users.require(principal.user.id))


@router.post("/2fa/enable", response_model=s.Message)
def enable_2fa(body: s.CodeIn, principal: Principal = Depends(current_principal),
               auth: AuthService = Depends(auth_service)):
    auth.set_totp(auth.users.require(principal.user.id), body.code, True)
    return {"message": "Two-factor authentication enabled"}


@router.post("/2fa/disable", response_model=s.Message)
def disable_2fa(body: s.CodeIn, principal: Principal = Depends(current_principal),
                auth: AuthService = Depends(auth_service)):
    auth.set_totp(auth.users.require(principal.user.id), body.code, False)
    return {"message": "Two-factor authentication disabled"}


@router.get("/sessions", response_model=list[s.SessionOut])
def sessions(principal: Principal = Depends(current_principal),
             auth: AuthService = Depends(auth_service)):
    items = [s.SessionOut.model_validate(x) for x in auth.active_sessions(principal.user.id)]
    for item in items:
        item.current = item.id == principal.session_id
    return items


@router.delete("/sessions/{session_id}", response_model=s.Message)
def revoke(session_id: str, principal: Principal = Depends(current_principal),
           auth: AuthService = Depends(auth_service)):
    item = auth.sessions.get(session_id)
    if item is None or item.user_id != principal.user.id:
        raise NotFoundError("Session not found")
    item.revoked_at = utcnow()
    auth.commit()
    return {"message": "Device signed out"}
