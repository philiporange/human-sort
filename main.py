"""
Main FastAPI application for Human Sort.

A mobile-friendly web app for human-in-the-loop data labeling with swipe gestures.
Supports uploading JSONL datasets and organizing users into groups for collaborative
labeling with different assignment modes (once per user vs once per sample).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from src.human_sort.database import initialize_application
from api.routes import api_router

app = FastAPI(title="Human Sort")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"], 
    allow_headers=["*"], 
    allow_credentials=True
)

# Serve static files from the static directory
app.mount("/static", StaticFiles(directory="static"), name="static")

# Initialize application (database, directories, default admin)
initialize_application()


# Root endpoint - serve the main UI
@app.get("/")
def root():
    return FileResponse("static/index.html")

# Include all API routes
app.include_router(api_router)