"""
Authentication API routes for Human Sort.

Handles user registration, login, and session management.
"""

import datetime

from fastapi import APIRouter, Request, Response, HTTPException, Depends
from pydantic import BaseModel, EmailStr, field_validator, Field
from peewee import IntegrityError

from ..models import User
from ..auth import (
    hash_password, SessionManager, UserManager, get_current_user, get_client_info
)
from ..config import SESSION_COOKIE_NAME, SESSION_MAX_AGE_DAYS, COOKIE_SECURE


router = APIRouter()


class RegisterBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, description="Password must be at least 8 characters")
    display_name: str = Field(min_length=1, max_length=100)
    is_admin: bool = False

    @field_validator('display_name')
    @classmethod
    def validate_display_name(cls, v):
        if not v.strip():
            raise ValueError('Display name cannot be empty')
        return v.strip()


class LoginBody(BaseModel):
    email: EmailStr
    password: str


def set_session_cookie(response: Response, session_id: str, expires_at: datetime.datetime):
    """Set session cookie with secure attributes."""
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        expires=expires_at.strftime("%a, %d %b %Y %H:%M:%S GMT"),
        path="/"
    )


@router.post("/register")
def register(body: RegisterBody):
    """Register a new user account."""
    try:
        u = User.create(
            email=body.email,
            password_hash=hash_password(body.password),
            display_name=body.display_name,
            is_admin=body.is_admin
        )
        return {"ok": True, "user_id": u.id}
    except IntegrityError:
        raise HTTPException(400, "Email already exists")


@router.post("/login")
def login(body: LoginBody, request: Request, response: Response):
    """Authenticate user and create session."""
    user = UserManager.authenticate_user(body.email, body.password)
    if not user:
        raise HTTPException(401, "Invalid email/password")

    ip, ua = get_client_info(request)
    session_id = SessionManager.create_session(user, ip, ua)
    session = SessionManager.validate_session(session_id)

    set_session_cookie(response, session_id, session.expires_at)

    return {
        "ok": True,
        "is_admin": user.is_admin,
        "display_name": user.display_name
    }


@router.post("/logout")
async def logout(request: Request, response: Response, user: User = Depends(get_current_user)):
    """Logout - delete session and cookie."""
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if session_id:
        SessionManager.delete_session(session_id)
        response.delete_cookie(SESSION_COOKIE_NAME, path="/")

    return {"ok": True}


@router.get("/me")
async def get_me(user: User = Depends(get_current_user)):
    """Get current user info."""
    return {
        "user_id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "is_admin": user.is_admin
    }
