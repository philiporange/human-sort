"""
Authentication API routes for Human Sort.

Handles user registration, login, and JWT token management.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, EmailStr, validator, Field
from peewee import IntegrityError

from src.human_sort.models import User
from src.human_sort.auth import (
    hash_password, verify_password, create_token, get_current_user
)

router = APIRouter()

class RegisterBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, description="Password must be at least 8 characters")
    display_name: str = Field(min_length=1, max_length=100)
    is_admin: bool = False
    
    @validator('display_name')
    def validate_display_name(cls, v):
        if not v.strip():
            raise ValueError('Display name cannot be empty')
        return v.strip()

class LoginBody(BaseModel):
    email: EmailStr
    password: str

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
def login(body: LoginBody):
    """Authenticate user and return JWT token."""
    try:
        u = User.get(User.email == body.email)
    except User.DoesNotExist:
        raise HTTPException(401, "Invalid email/password")
    
    if not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Invalid email/password")
    
    token = create_token(u)
    return {
        "ok": True, 
        "token": token, 
        "is_admin": u.is_admin, 
        "display_name": u.display_name
    }