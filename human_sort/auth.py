"""
Session-based authentication for Human Sort.

Implements secure HTTP-only session cookies with:
- Password hashing using bcrypt via passlib
- Session creation and validation
- FastAPI dependency injection for authentication
- Admin role checking
"""

import datetime
import secrets
from typing import Optional

from passlib.context import CryptContext
from fastapi import Request, HTTPException, Depends, status

from .config import SESSION_COOKIE_NAME, SESSION_MAX_AGE_DAYS
from .models import User, Session


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def generate_secure_token(length: int = 32) -> str:
    """Generate cryptographically secure random token."""
    return secrets.token_urlsafe(length)


def hash_password(password: str) -> str:
    """Hash password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


class SessionManager:
    """Manages sessions with expiration."""

    @staticmethod
    def create_session(
        user: User,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> str:
        """Create new session, return session_id."""
        session_id = generate_secure_token()
        now = datetime.datetime.now()
        expires_at = now + datetime.timedelta(days=SESSION_MAX_AGE_DAYS)

        Session.create(
            session_id=session_id,
            user=user,
            expires_at=expires_at,
            ip_address=ip_address,
            user_agent=user_agent
        )
        return session_id

    @staticmethod
    def validate_session(session_id: str) -> Optional[Session]:
        """Validate session, return None if expired or not found."""
        try:
            session = Session.get(Session.session_id == session_id)
            if session.expires_at < datetime.datetime.now():
                SessionManager.delete_session(session_id)
                return None
            return session
        except Session.DoesNotExist:
            return None

    @staticmethod
    def delete_session(session_id: str) -> bool:
        """Delete session."""
        try:
            session = Session.get(Session.session_id == session_id)
            session.delete_instance()
            return True
        except Session.DoesNotExist:
            return False


class UserManager:
    """Manages user accounts."""

    @staticmethod
    def create_user(
        email: str,
        password: str,
        display_name: str,
        is_admin: bool = False
    ) -> User:
        """Create user with hashed password."""
        hashed = hash_password(password)
        return User.create(
            email=email,
            password_hash=hashed,
            display_name=display_name,
            is_admin=is_admin
        )

    @staticmethod
    def authenticate_user(email: str, password: str) -> Optional[User]:
        """Authenticate by email/password."""
        try:
            user = User.get(User.email == email)
            if verify_password(password, user.password_hash):
                return user
            return None
        except User.DoesNotExist:
            return None

    @staticmethod
    def get_user_by_id(user_id: int) -> Optional[User]:
        """Get user by ID."""
        try:
            return User.get_by_id(user_id)
        except User.DoesNotExist:
            return None


def get_client_info(request: Request) -> tuple[Optional[str], Optional[str]]:
    """Extract client IP and user agent."""
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent")
    return ip, ua


async def get_current_user(request: Request) -> User:
    """Get current authenticated user from session cookie."""
    session_id = request.cookies.get(SESSION_COOKIE_NAME)
    if not session_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )

    session = SessionManager.validate_session(session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired"
        )

    user = UserManager.get_user_by_id(session.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    request.state.user = user
    request.state.session = session
    return user


async def require_admin(user: User = Depends(get_current_user)) -> User:
    """Require admin privileges."""
    if not user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )
    return user
