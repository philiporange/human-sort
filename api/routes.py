"""
API router module that combines all route modules for Human Sort.

Organizes all API endpoints under their respective prefixes and provides
a single router to include in the main application.
"""

from fastapi import APIRouter

from .auth import router as auth_router
from .admin import router as admin_router
from .labeling import router as labeling_router
from .progress import router as progress_router
from .users import router as users_router

# Create main API router
api_router = APIRouter()

# Include all sub-routers with appropriate prefixes
api_router.include_router(auth_router, prefix="/auth", tags=["authentication"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"])
api_router.include_router(labeling_router, prefix="/label", tags=["labeling"])
api_router.include_router(progress_router, prefix="/progress", tags=["progress"])
api_router.include_router(users_router, prefix="/user", tags=["users"])