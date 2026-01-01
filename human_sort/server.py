"""
FastAPI server for Human Sort.

A mobile-friendly web app for human-in-the-loop data labeling with swipe gestures.
Supports uploading JSONL datasets and organizing users into groups for collaborative
labeling with different assignment modes (once per user vs once per sample).
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from .api.routes import api_router
from .database import initialize_application


app = FastAPI(title="Human Sort")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True
)

# Static files directory
static_dir = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Initialize application (database, directories, default admin)
initialize_application()


@app.get("/")
def root():
    """Serve the main UI."""
    return FileResponse(static_dir / "index.html")


@app.get("/login")
def login_page():
    """Serve the login page."""
    return FileResponse(static_dir / "index.html")


@app.get("/classify")
def classify_page():
    """Serve the classification page."""
    return FileResponse(static_dir / "classify.html")


@app.get("/projects")
def projects_page():
    """Serve the projects page."""
    return FileResponse(static_dir / "projects.html")


@app.get("/users")
def users_page():
    """Serve the users page."""
    return FileResponse(static_dir / "users.html")


app.include_router(api_router)
