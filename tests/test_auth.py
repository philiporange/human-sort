"""
Tests for Human Sort authentication.
"""

import pytest
from src.human_sort.auth import hash_password, verify_password, create_token
from src.human_sort.models import User


def test_password_hashing():
    """Test password hashing and verification."""
    password = "test_password_123"
    hashed = hash_password(password)
    
    assert hashed != password
    assert verify_password(password, hashed) == True
    assert verify_password("wrong_password", hashed) == False


def test_jwt_token_creation():
    """Test JWT token creation."""
    # Create a mock user object
    class MockUser:
        def __init__(self):
            self.id = 1
            self.email = "test@example.com"
            self.is_admin = False
    
    user = MockUser()
    token = create_token(user)
    
    assert isinstance(token, str)
    assert len(token) > 0
    # JWT tokens should have 3 parts separated by dots
    assert len(token.split('.')) == 3