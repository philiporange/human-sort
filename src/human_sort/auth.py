"""
Authentication system for Human Sort using JWT tokens and bcrypt password hashing.

Provides secure user authentication with:
- Password hashing using bcrypt
- JWT token creation and validation
- FastAPI dependency injection for authentication
- Admin role checking
"""

import os
import time
import bcrypt
import jwt
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from peewee import DoesNotExist
from .models import User

JWT_SECRET = os.getenv('JWT_SECRET', 'dev-not-secure')
JWT_ALG = 'HS256'
auth_scheme = HTTPBearer()

def hash_password(pw: str) -> str:
    """Hash a password using bcrypt."""
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, h: str) -> bool:
    """Verify a password against its hash."""
    return bcrypt.checkpw(pw.encode(), h.encode())

def create_token(user: User) -> str:
    """Create a JWT token for the given user."""
    payload = {
        "sub": user.id,
        "email": user.email,
        "is_admin": user.is_admin,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60*60*24*30  # 30 days
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def get_current_user(token: HTTPAuthorizationCredentials = Depends(auth_scheme)) -> User:
    """FastAPI dependency to get the current authenticated user."""
    try:
        payload = jwt.decode(token.credentials, JWT_SECRET, algorithms=[JWT_ALG])
        user_id = payload["sub"]
        user = User.get_by_id(user_id)
        return user
    except (jwt.ExpiredSignatureError, jwt.DecodeError, KeyError, DoesNotExist):
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

def require_admin(user: User = Depends(get_current_user)) -> User:
    """FastAPI dependency to require admin privileges."""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin only.")
    return user