import hashlib
import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone

import httpx
from azure.communication.email import EmailClient
from azure.core.exceptions import AzureError
from azure.identity import DefaultAzureCredential
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import false, select, true, update
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import LoginSession, Otp, Staff
from .schemas import EmailInput, StaffOutput, VerifyInput

router = APIRouter(prefix="/api/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def otp_digest(code: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", code.encode(), salt.encode(), 100_000).hex()


def current_user(request: Request, db: Session = Depends(get_db)) -> Staff:
    token = request.cookies.get("visitor_session", "")
    session = db.get(LoginSession, digest(token))
    if not session or session.expires_at <= utc_now():
        raise HTTPException(401, "Sign in to continue")
    user = db.get(Staff, session.staff_id)
    if not user or not user.is_active:
        raise HTTPException(401, "Account is inactive")
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        allowed_origin = settings().public_origin or str(request.base_url).rstrip("/")
        if origin and origin != allowed_origin:
            raise HTTPException(403, "Cross-origin request rejected")
    return user


def admin(user: Staff = Depends(current_user)) -> Staff:
    if user.role != "admin":
        raise HTTPException(403, "System administrator access required")
    return user


@router.get("/me", response_model=StaffOutput)
def me(user: Staff = Depends(current_user)):
    return user


@router.post("/request")
def request_otp(body: EmailInput, db: Session = Depends(get_db)):
    email = str(body.email).lower()
    user = db.scalar(select(Staff).where(Staff.email == email, Staff.is_active == true()))
    message = {"message": "If your account is active, a sign-in code has been emailed."}
    if not user:
        return message
    now = utc_now()
    old = db.get(Otp, email)
    if old and (now - old.created_at).total_seconds() < 60:
        raise HTTPException(429, "Wait one minute before requesting another code")
    config = settings()
    if not config.testing and (not config.email_from or not (config.sendgrid_api_key or config.acs_endpoint)):
        logger.error("OTP delivery is not configured")
        raise HTTPException(503, "Email delivery is not configured; contact your administrator")
    code = f"{secrets.randbelow(1_000_000):06d}"
    salt = secrets.token_hex(32)
    if old:
        db.delete(old)
        db.flush()
    record = Otp(
        email=email,
        digest=otp_digest(code, salt),
        salt=salt,
        expires_at=now + timedelta(minutes=10),
        created_at=now,
        attempts=0,
        used=False,
    )
    db.add(record)
    db.flush()
    if not config.testing:
        try:
            text = f"Your code is {code}. It expires in 10 minutes."
            if config.sendgrid_api_key:
                response = httpx.post(
                    "https://api.sendgrid.com/v3/mail/send",
                    headers={"Authorization": f"Bearer {config.sendgrid_api_key}"},
                    json={
                        "personalizations": [{"to": [{"email": email}]}],
                        "from": {"email": config.email_from},
                        "subject": "Visitors App sign-in code",
                        "content": [{"type": "text/plain", "value": text}],
                    },
                    timeout=20,
                )
                response.raise_for_status()
            else:
                with EmailClient(config.acs_endpoint, DefaultAzureCredential()) as client:
                    result = client.begin_send(
                        {
                            "senderAddress": config.email_from,
                            "recipients": {"to": [{"address": email}]},
                            "content": {"subject": "Visitors App sign-in code", "plainText": text},
                        }
                    ).result(timeout=30)
                    if result.get("status") != "Succeeded":
                        db.rollback()
                        logger.error("OTP email provider reported status: %s", result.get("status"))
                        raise HTTPException(502, "Email delivery did not succeed; please try again later")
        except (httpx.HTTPError, AzureError, TimeoutError):
            db.rollback()
            logger.exception("OTP email delivery failed")
            raise HTTPException(502, "Could not send the code. Please try again later.") from None
    db.commit()
    return message


@router.post("/verify", response_model=StaffOutput)
def verify(body: VerifyInput, response: Response, db: Session = Depends(get_db)):
    email = str(body.email).lower()
    now = utc_now()
    record = db.get(Otp, email)
    user = db.scalar(select(Staff).where(Staff.email == email, Staff.is_active == true()))
    if not record or not user or record.used or record.expires_at <= now or record.attempts >= 5:
        raise HTTPException(401, "Invalid or expired code")
    # Conditional updates make the attempt limit and single use atomic across workers.
    claimed = db.execute(
        update(Otp)
        .where(
            Otp.email == email,
            Otp.used == false(),
            Otp.attempts < 5,
            Otp.expires_at > now,
        )
        .values(attempts=Otp.attempts + 1)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(401, "Invalid or expired code")
    if not hmac.compare_digest(record.digest, otp_digest(body.code, record.salt)):
        db.commit()
        raise HTTPException(401, "Invalid or expired code")
    consumed = db.execute(update(Otp).where(Otp.email == email, Otp.used == false()).values(used=True))
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(401, "Invalid or expired code")
    token = secrets.token_urlsafe(48)
    db.add(LoginSession(digest=digest(token), staff_id=user.id, expires_at=now + timedelta(hours=12)))
    db.commit()
    response.set_cookie(
        "visitor_session",
        token,
        httponly=True,
        secure=settings().cookie_secure,
        samesite="strict",
        max_age=43200,
        path="/",
    )
    return user


@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    record = db.get(LoginSession, digest(request.cookies.get("visitor_session", "")))
    if record:
        db.delete(record)
        db.commit()
    response.delete_cookie("visitor_session", path="/")
    return {"message": "Signed out"}
