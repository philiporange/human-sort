"""
User API routes for Human Sort.

Handles user-specific functionality like getting user groups and projects.
"""

from fastapi import APIRouter, Depends

from src.human_sort.models import User, DatasetGroupAssignment, Dataset
from src.human_sort.auth import get_current_user

router = APIRouter()

@router.get("/groups")
def get_user_groups(user: User = Depends(get_current_user)):
    """Get groups that the current user belongs to."""
    groups = [membership.group.name for membership in user.memberships]
    return {"ok": True, "groups": groups}

@router.get("/projects")
def get_user_projects(user: User = Depends(get_current_user)):
    """Get projects accessible to the current user through their groups."""
    # Get user's groups
    user_groups = [membership.group for membership in user.memberships]
    
    # Get assignments for those groups
    assignments = list(DatasetGroupAssignment.select().where(
        DatasetGroupAssignment.group.in_(user_groups)
    ))
    
    # Get unique projects from those assignments
    project_ids = list(set(assignment.dataset.id for assignment in assignments))
    projects = []
    
    for dataset in Dataset.select().where(Dataset.id.in_(project_ids)):
        # Get assignment info for this project
        user_assignments = [a for a in assignments if a.dataset.id == dataset.id]
        
        projects.append({
            "id": dataset.id,
            "name": dataset.name, 
            "description": dataset.description,
            "total_samples": dataset.total_samples,
            "assignments": [
                {
                    "group_name": assignment.group.name,
                    "group_id": assignment.group.id,
                    "mode": assignment.mode
                } for assignment in user_assignments
            ]
        })
    
    return {"ok": True, "projects": projects}