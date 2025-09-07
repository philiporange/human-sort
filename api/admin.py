"""
Admin API routes for Human Sort.

Handles project management, user management, group management, dataset operations,
and data export functionality - all restricted to admin users.
"""

import os
import json
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, validator, Field
from peewee import IntegrityError
import io

from src.human_sort.models import (
    User, Group, GroupMembership, Dataset, Sample, Label, 
    DatasetGroupAssignment
)
from src.human_sort.auth import require_admin
from src.human_sort.management import (
    create_labeling_users, create_project_from_jsonl, assign_project_to_group,
    get_project_info, list_projects
)

router = APIRouter()

class CreateGroupBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    
    @validator('name')
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError('Group name cannot be empty')
        return v.strip()

class AddUserToGroupBody(BaseModel):
    group_id: int = Field(gt=0, description="Group ID must be positive")
    user_id: int = Field(gt=0, description="User ID must be positive")

class AssignDatasetBody(BaseModel):
    dataset_id: int = Field(gt=0, description="Dataset ID must be positive")
    group_id: int = Field(gt=0, description="Group ID must be positive")
    mode: str = Field(pattern=r'^(ONCE_PER_USER|ONCE_PER_SAMPLE)$', 
                     description="Mode must be ONCE_PER_USER or ONCE_PER_SAMPLE")
    categories: Optional[List[str]] = Field(default=None, description="Classification categories (defaults to ['accept', 'reject'])")

class CreateProjectBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(max_length=500, default=None)
    
    @validator('name')
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError('Project name cannot be empty')
        return v.strip()

class GenerateUsersBody(BaseModel):
    count: int = Field(gt=0, le=100, description="Number of users to create (1-100)")
    group_name: str = Field(min_length=1, max_length=100, default="default")
    base_username: str = Field(min_length=1, max_length=20, default="labeler")
    
    @validator('group_name')
    def validate_group_name(cls, v):
        return v.strip()
    
    @validator('base_username')
    def validate_base_username(cls, v):
        # Only allow alphanumeric and underscore
        cleaned = ''.join(c for c in v if c.isalnum() or c == '_').lower()
        if not cleaned:
            raise ValueError('Base username must contain alphanumeric characters')
        return cleaned[:20]  # Limit length

class AssignProjectToGroupBody(BaseModel):
    project_name: str = Field(min_length=1, max_length=100)
    group_name: str = Field(min_length=1, max_length=100)
    mode: str = Field(pattern=r'^(ONCE_PER_USER|ONCE_PER_SAMPLE)$',
                     description="Mode must be ONCE_PER_USER or ONCE_PER_SAMPLE")
    categories: Optional[List[str]] = Field(default=None, description="Classification categories (defaults to ['accept', 'reject'])")
    
    @validator('project_name', 'group_name')
    def validate_names(cls, v):
        return v.strip()
    
    @validator('categories')
    def validate_categories(cls, v):
        if v is None:
            return None
        if len(v) < 2:
            raise ValueError('Must have at least 2 categories')
        if len(v) > 10:
            raise ValueError('Cannot have more than 10 categories')
        # Remove duplicates and empty strings
        cleaned = [cat.strip() for cat in v if cat and cat.strip()]
        if len(cleaned) < 2:
            raise ValueError('Must have at least 2 valid categories')
        return cleaned

# Project Management API endpoints
@router.get("/projects", dependencies=[Depends(require_admin)])
def list_all_projects():
    """List all projects (admin only)."""
    return {"ok": True, "projects": list_projects()}

@router.get("/projects/{project_name}", dependencies=[Depends(require_admin)])
def get_project_details(project_name: str):
    """Get detailed information about a specific project (admin only)."""
    info = get_project_info(project_name)
    if not info:
        raise HTTPException(404, "Project not found")
    return {"ok": True, "project": info}

@router.post("/projects/create", dependencies=[Depends(require_admin)])
async def create_project(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...)
):
    """Create a new project from JSONL file (admin only)."""
    # Validate inputs
    body = CreateProjectBody(name=name, description=description)
    
    # Validate file type
    if not file.filename or not file.filename.lower().endswith('.jsonl'):
        raise HTTPException(400, "File must be a .jsonl file")
    
    # Read and validate file
    content = await file.read()
    
    # Validate file size (max 100MB)
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(400, "File size must be less than 100MB")
    
    try:
        content_str = content.decode('utf-8')
    except UnicodeDecodeError:
        raise HTTPException(400, "File must be valid UTF-8 encoded text")
    
    try:
        project, sample_count = create_project_from_jsonl(
            name=body.name,
            jsonl_content=content_str,
            description=body.description
        )
        
        return {
            "ok": True,
            "project_id": project.id,
            "project_name": project.name,
            "total_samples": sample_count
        }
        
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to create project: {str(e)}")

@router.post("/projects/assign", dependencies=[Depends(require_admin)])
def assign_project_to_group_endpoint(body: AssignProjectToGroupBody):
    """Assign a project to a group for labeling (admin only)."""
    try:
        success = assign_project_to_group(
            project_name=body.project_name,
            group_name=body.group_name,
            mode=body.mode,
            categories=body.categories
        )
        
        if not success:
            raise HTTPException(400, "Project already assigned to this group")
        
        return {"ok": True}
        
    except ValueError as e:
        raise HTTPException(404, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to assign project: {str(e)}")

@router.put("/projects/assignments/update", dependencies=[Depends(require_admin)])
def update_project_assignment(body: AssignProjectToGroupBody):
    """Update an existing project assignment (admin only)."""
    try:
        # Get project and group
        try:
            project = Dataset.get(Dataset.name == body.project_name)
        except Dataset.DoesNotExist:
            raise HTTPException(404, f"Project '{body.project_name}' not found")
        
        try:
            group = Group.get(Group.name == body.group_name)
        except Group.DoesNotExist:
            raise HTTPException(404, f"Group '{body.group_name}' not found")
        
        # Get existing assignment
        try:
            assignment = DatasetGroupAssignment.get(
                (DatasetGroupAssignment.dataset == project) &
                (DatasetGroupAssignment.group == group)
            )
        except DatasetGroupAssignment.DoesNotExist:
            raise HTTPException(404, "Assignment not found")
        
        # Update the assignment
        categories = body.categories or ["accept", "reject"]
        assignment.mode = body.mode
        assignment.categories = json.dumps(categories)
        assignment.save()
        
        return {"ok": True, "message": "Assignment updated successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to update assignment: {str(e)}")

# User Management API endpoints
@router.post("/users/generate", dependencies=[Depends(require_admin)])
def generate_users(body: GenerateUsersBody):
    """Generate multiple users with automatic credentials (admin only)."""
    try:
        users = create_labeling_users(
            count=body.count,
            group_name=body.group_name,
            base_username=body.base_username
        )
        
        return {
            "ok": True,
            "users_created": len(users),
            "group_name": body.group_name,
            "users": users
        }
        
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Failed to generate users: {str(e)}")

@router.get("/users", dependencies=[Depends(require_admin)])
def list_users():
    """List all users (admin only)."""
    users = []
    for user in User.select():
        # Get user's groups
        groups = [membership.group.name for membership in user.memberships]
        
        users.append({
            "id": user.id,
            "email": user.email,
            "display_name": user.display_name,
            "is_admin": user.is_admin,
            "groups": groups
        })
    
    return {"ok": True, "users": users}

# Admin routes for groups and assignments
@router.post("/groups", dependencies=[Depends(require_admin)])
def create_group(body: CreateGroupBody):
    """Create a new group (admin only)."""
    g = Group.create(name=body.name)
    return {"ok": True, "group_id": g.id}

@router.post("/groups/add-user", dependencies=[Depends(require_admin)])
def add_user_to_group(body: AddUserToGroupBody):
    """Add a user to a group (admin only)."""
    try:
        GroupMembership.create(group=body.group_id, user=body.user_id)
    except IntegrityError:
        pass  # User already in group
    return {"ok": True}

@router.post("/datasets/assign", dependencies=[Depends(require_admin)])
def assign_dataset(body: AssignDatasetBody):
    """Assign a dataset to a group with labeling mode (admin only)."""
    try:
        # Verify dataset exists
        dataset = Dataset.get_by_id(body.dataset_id)
    except Dataset.DoesNotExist:
        raise HTTPException(404, "Dataset not found")
    
    try:
        # Verify group exists
        group = Group.get_by_id(body.group_id)
    except Group.DoesNotExist:
        raise HTTPException(404, "Group not found")
    
    # Prepare categories - use defaults if not provided
    categories = body.categories or ["accept", "reject"]
    categories_json = json.dumps(categories)
    
    try:
        DatasetGroupAssignment.create(
            dataset=body.dataset_id, 
            group=body.group_id, 
            mode=body.mode,
            categories=categories_json
        )
    except IntegrityError:
        raise HTTPException(400, "Dataset already assigned to this group")
    
    return {"ok": True}

# Admin route for uploading JSONL datasets
@router.post("/datasets/upload", dependencies=[Depends(require_admin)])
async def upload_dataset(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...)
):
    """Upload a JSONL file to create a new dataset (admin only)."""
    # Validate name
    if not name or not name.strip():
        raise HTTPException(400, "Dataset name cannot be empty")
    
    name = name.strip()
    if len(name) > 100:
        raise HTTPException(400, "Dataset name must be 100 characters or less")
    
    # Validate file type
    if not file.filename or not file.filename.lower().endswith('.jsonl'):
        raise HTTPException(400, "File must be a .jsonl file")
    
    # Check if dataset name already exists
    try:
        Dataset.get(Dataset.name == name)
        raise HTTPException(400, f"Dataset with name '{name}' already exists")
    except Dataset.DoesNotExist:
        pass  # Good, name is available
    
    uploads_dir = os.path.expanduser("~/.human_sort/uploads")
    os.makedirs(uploads_dir, exist_ok=True)
    
    dst_path = os.path.join(uploads_dir, f"{name}.jsonl")
    content = await file.read()
    
    # Validate file size (max 100MB)
    if len(content) > 100 * 1024 * 1024:
        raise HTTPException(400, "File size must be less than 100MB")
    
    try:
        with open(dst_path, "wb") as f:
            f.write(content)
    except IOError as e:
        raise HTTPException(500, f"Failed to save file: {str(e)}")

    ds = Dataset.create(
        name=name, 
        description=description, 
        source_filename=os.path.basename(dst_path)
    )
    
    total = 0
    for line in content.decode('utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        # Validate JSON
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        
        Sample.create(dataset=ds, payload=json.dumps(obj))
        total += 1
    
    ds.total_samples = total
    ds.save()
    
    return {"ok": True, "dataset_id": ds.id, "total_samples": total}

# Export labeled data
@router.get("/export/jsonl", dependencies=[Depends(require_admin)])
def export_jsonl(dataset_id: int, group_name: str, category_filter: Optional[str] = None):
    """Export labeled data as downloadable JSONL file (admin only)."""
    try:
        # Verify group exists by name
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise HTTPException(404, f"Group '{group_name}' not found")
    
    q = Label.select().where(
        (Label.dataset == dataset_id) & (Label.group == group.id)
    )
    if category_filter:
        q = q.where(Label.category == category_filter)

    # Generate filename for download
    filename = f"dataset_{dataset_id}_group_{group_name}"
    if category_filter:
        filename += f"_{category_filter}"
    filename += ".jsonl"

    # Create JSONL content in memory
    def generate_jsonl():
        for lbl in q:
            obj = json.loads(lbl.sample.payload)
            row = {
                "sample_id": lbl.sample.id,
                "dataset_id": dataset_id,
                "group_id": group.id,
                "group_name": group_name,
                "category": lbl.category,
                "payload": obj,
            }
            if lbl.metadata:
                row["metadata"] = json.loads(lbl.metadata)
            yield json.dumps(row, ensure_ascii=False) + "\n"

    return StreamingResponse(
        io.StringIO("".join(generate_jsonl())),
        media_type="application/jsonlines",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/export/partial-classification", dependencies=[Depends(require_admin)])
def export_partial_classification(dataset_id: int, group_name: str, include_unsorted: bool = True):
    """
    Export partially-classified projects with all samples including unsorted ones as downloadable JSONL.
    
    This endpoint exports both labeled and unlabeled samples from a dataset/group assignment.
    Labeled samples retain their original categories, while unlabeled samples get the 
    'unsorted' category if include_unsorted is True.
    """
    try:
        # Verify dataset exists
        dataset = Dataset.get_by_id(dataset_id)
    except Dataset.DoesNotExist:
        raise HTTPException(404, "Dataset not found")
    
    try:
        # Verify group exists by name
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise HTTPException(404, f"Group '{group_name}' not found")
    
    # Verify assignment exists
    try:
        assignment = DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == dataset_id) & 
            (DatasetGroupAssignment.group == group.id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    # Generate filename for download
    filename = f"partial_classification_dataset_{dataset_id}_group_{group_name}.jsonl"
    
    # Get all samples for the dataset
    all_samples = Sample.select().where(Sample.dataset == dataset_id).order_by(Sample.id)
    
    # Get all labels for this dataset/group combination
    labels_map = {}
    for label in Label.select().where(
        (Label.dataset == dataset_id) & (Label.group == group.id)
    ):
        labels_map[label.sample_id] = label
    
    # Track stats for response
    exported_count = 0
    labeled_count = 0
    unsorted_count = 0
    
    def generate_jsonl():
        nonlocal exported_count, labeled_count, unsorted_count
        
        for sample in all_samples:
            obj = json.loads(sample.payload)
            
            if sample.id in labels_map:
                # Sample has been labeled
                label = labels_map[sample.id]
                row = {
                    "sample_id": sample.id,
                    "dataset_id": dataset_id,
                    "group_id": group.id,
                    "group_name": group_name,
                    "category": label.category,
                    "payload": obj,
                    "labeled": True,
                    "user_id": label.user_id
                }
                if label.metadata:
                    row["metadata"] = json.loads(label.metadata)
                labeled_count += 1
            else:
                # Sample has not been labeled - mark as unsorted
                if include_unsorted:
                    row = {
                        "sample_id": sample.id,
                        "dataset_id": dataset_id,
                        "group_id": group.id,
                        "group_name": group_name,
                        "category": "unsorted",
                        "payload": obj,
                        "labeled": False
                    }
                    unsorted_count += 1
                else:
                    continue  # Skip unlabeled samples if not including unsorted
            
            exported_count += 1
            yield json.dumps(row, ensure_ascii=False) + "\n"
    
    return StreamingResponse(
        io.StringIO("".join(generate_jsonl())),
        media_type="application/jsonlines",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/export/summary", dependencies=[Depends(require_admin)])
def export_summary(dataset_id: int, group_name: str):
    """Export a summary of all classifications for the dataset/group."""
    try:
        dataset = Dataset.get_by_id(dataset_id)
    except Dataset.DoesNotExist:
        raise HTTPException(404, "Dataset not found")
    
    try:
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise HTTPException(404, f"Group '{group_name}' not found")
    
    try:
        assignment = DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == dataset_id) & 
            (DatasetGroupAssignment.group == group.id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    filename = f"summary_dataset_{dataset.name}_group_{group_name}.jsonl"
    
    # Get all labels for this dataset/group
    labels = Label.select().where(
        (Label.dataset == dataset_id) & (Label.group == group.id)
    ).order_by(Label.sample_id)
    
    def generate_summary():
        for label in labels:
            obj = json.loads(label.sample.payload)
            row = {
                "sample_id": label.sample.id,
                "category": label.category,
                "payload": obj,
                "metadata": {
                    "user_id": label.user_id
                }
            }
            # Merge any existing metadata
            if label.metadata:
                existing_metadata = json.loads(label.metadata)
                row["metadata"].update(existing_metadata)
            yield json.dumps(row, ensure_ascii=False) + "\n"

    return StreamingResponse(
        io.StringIO("".join(generate_summary())),
        media_type="application/jsonlines", 
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.get("/export/category", dependencies=[Depends(require_admin)])
def export_by_category(dataset_id: int, group_name: str, category: str):
    """Export all samples classified as a specific category."""
    try:
        dataset = Dataset.get_by_id(dataset_id)
    except Dataset.DoesNotExist:
        raise HTTPException(404, "Dataset not found")
    
    try:
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise HTTPException(404, f"Group '{group_name}' not found")

    filename = f"category_{category}_dataset_{dataset.name}_group_{group_name}.jsonl"
    
    # Get all labels for this category
    labels = Label.select().where(
        (Label.dataset == dataset_id) & 
        (Label.group == group.id) &
        (Label.category == category)
    ).order_by(Label.sample_id)
    
    def generate_category():
        for label in labels:
            # For category exports, just output the raw sample payload
            obj = json.loads(label.sample.payload)
            yield json.dumps(obj, ensure_ascii=False) + "\n"

    return StreamingResponse(
        io.StringIO("".join(generate_category())),
        media_type="application/jsonlines",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )