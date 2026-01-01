"""
Admin API routes for Human Sort.

Handles project management, user management, group management, dataset operations,
and data export functionality - all restricted to admin users.
"""

import io
import json
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator, Field
from peewee import IntegrityError

from ..config import UPLOADS_DIR
from ..models import (
    User, Group, GroupMembership, Dataset, Sample, Label,
    DatasetGroupAssignment
)
from ..auth import require_admin
from ..management import (
    create_labeling_users, create_project_from_jsonl, assign_project_to_group,
    get_project_info, list_projects
)


router = APIRouter()


class CreateGroupBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator('name')
    @classmethod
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
    categories: Optional[List[str]] = Field(
        default=None, description="Classification categories")


class CreateProjectBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = Field(max_length=500, default=None)

    @field_validator('name')
    @classmethod
    def validate_name(cls, v):
        if not v.strip():
            raise ValueError('Project name cannot be empty')
        return v.strip()


class GenerateUsersBody(BaseModel):
    count: int = Field(gt=0, le=100, description="Number of users to create (1-100)")
    group_name: str = Field(min_length=1, max_length=100, default="default")
    base_username: str = Field(min_length=1, max_length=20, default="labeler")

    @field_validator('group_name')
    @classmethod
    def validate_group_name(cls, v):
        return v.strip()

    @field_validator('base_username')
    @classmethod
    def validate_base_username(cls, v):
        cleaned = ''.join(c for c in v if c.isalnum() or c == '_').lower()
        if not cleaned:
            raise ValueError('Base username must contain alphanumeric characters')
        return cleaned[:20]


class AssignProjectToGroupBody(BaseModel):
    project_name: str = Field(min_length=1, max_length=100)
    group_name: str = Field(min_length=1, max_length=100)
    mode: str = Field(pattern=r'^(ONCE_PER_USER|ONCE_PER_SAMPLE)$',
                      description="Mode must be ONCE_PER_USER or ONCE_PER_SAMPLE")
    categories: Optional[List[str]] = Field(default=None)

    @field_validator('project_name', 'group_name')
    @classmethod
    def validate_names(cls, v):
        return v.strip()

    @field_validator('categories')
    @classmethod
    def validate_categories(cls, v):
        if v is None:
            return None
        if len(v) < 2:
            raise ValueError('Must have at least 2 categories')
        if len(v) > 10:
            raise ValueError('Cannot have more than 10 categories')
        cleaned = [cat.strip() for cat in v if cat and cat.strip()]
        if len(cleaned) < 2:
            raise ValueError('Must have at least 2 valid categories')
        return cleaned


@router.get("/projects")
async def list_all_projects(user: User = Depends(require_admin)):
    """List all projects (admin only)."""
    return {"ok": True, "projects": list_projects()}


@router.get("/projects/{project_name}")
async def get_project_details(project_name: str, user: User = Depends(require_admin)):
    """Get detailed information about a specific project (admin only)."""
    info = get_project_info(project_name)
    if not info:
        raise HTTPException(404, "Project not found")
    return {"ok": True, "project": info}


@router.post("/projects/create")
async def create_project(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(require_admin)
):
    """Create a new project from JSONL file (admin only)."""
    body = CreateProjectBody(name=name, description=description)

    if not file.filename or not file.filename.lower().endswith('.jsonl'):
        raise HTTPException(400, "File must be a .jsonl file")

    content = await file.read()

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


@router.post("/projects/assign")
async def assign_project_to_group_endpoint(
    body: AssignProjectToGroupBody,
    user: User = Depends(require_admin)
):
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


@router.put("/projects/assignments/update")
async def update_project_assignment(
    body: AssignProjectToGroupBody,
    user: User = Depends(require_admin)
):
    """Update an existing project assignment (admin only)."""
    try:
        try:
            project = Dataset.get(Dataset.name == body.project_name)
        except Dataset.DoesNotExist:
            raise HTTPException(404, f"Project '{body.project_name}' not found")

        try:
            group = Group.get(Group.name == body.group_name)
        except Group.DoesNotExist:
            raise HTTPException(404, f"Group '{body.group_name}' not found")

        try:
            assignment = DatasetGroupAssignment.get(
                (DatasetGroupAssignment.dataset == project) &
                (DatasetGroupAssignment.group == group)
            )
        except DatasetGroupAssignment.DoesNotExist:
            raise HTTPException(404, "Assignment not found")

        categories = body.categories or ["accept", "reject"]
        assignment.mode = body.mode
        assignment.categories = json.dumps(categories)
        assignment.save()

        return {"ok": True, "message": "Assignment updated successfully"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to update assignment: {str(e)}")


@router.post("/users/generate")
async def generate_users(body: GenerateUsersBody, user: User = Depends(require_admin)):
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


@router.get("/users")
async def list_users(user: User = Depends(require_admin)):
    """List all users (admin only)."""
    users = []
    for u in User.select():
        groups = [membership.group.name for membership in u.memberships]
        users.append({
            "id": u.id,
            "email": u.email,
            "display_name": u.display_name,
            "is_admin": u.is_admin,
            "groups": groups
        })

    return {"ok": True, "users": users}


@router.post("/groups")
async def create_group(body: CreateGroupBody, user: User = Depends(require_admin)):
    """Create a new group (admin only)."""
    g = Group.create(name=body.name)
    return {"ok": True, "group_id": g.id}


@router.post("/groups/add-user")
async def add_user_to_group(body: AddUserToGroupBody, user: User = Depends(require_admin)):
    """Add a user to a group (admin only)."""
    try:
        GroupMembership.create(group=body.group_id, user=body.user_id)
    except IntegrityError:
        pass
    return {"ok": True}


@router.post("/datasets/assign")
async def assign_dataset(body: AssignDatasetBody, user: User = Depends(require_admin)):
    """Assign a dataset to a group with labeling mode (admin only)."""
    try:
        dataset = Dataset.get_by_id(body.dataset_id)
    except Dataset.DoesNotExist:
        raise HTTPException(404, "Dataset not found")

    try:
        group = Group.get_by_id(body.group_id)
    except Group.DoesNotExist:
        raise HTTPException(404, "Group not found")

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


@router.post("/datasets/upload")
async def upload_dataset(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...),
    user: User = Depends(require_admin)
):
    """Upload a JSONL file to create a new dataset (admin only)."""
    if not name or not name.strip():
        raise HTTPException(400, "Dataset name cannot be empty")

    name = name.strip()
    if len(name) > 100:
        raise HTTPException(400, "Dataset name must be 100 characters or less")

    if not file.filename or not file.filename.lower().endswith('.jsonl'):
        raise HTTPException(400, "File must be a .jsonl file")

    try:
        Dataset.get(Dataset.name == name)
        raise HTTPException(400, f"Dataset with name '{name}' already exists")
    except Dataset.DoesNotExist:
        pass

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    dst_path = UPLOADS_DIR / f"{name}.jsonl"
    content = await file.read()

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
        source_filename=dst_path.name
    )

    total = 0
    for line in content.decode('utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue

        Sample.create(dataset=ds, payload=json.dumps(obj))
        total += 1

    ds.total_samples = total
    ds.save()

    return {"ok": True, "dataset_id": ds.id, "total_samples": total}


@router.get("/export/jsonl")
async def export_jsonl(
    dataset_id: int,
    group_name: str,
    category_filter: Optional[str] = None,
    user: User = Depends(require_admin)
):
    """Export labeled data as downloadable JSONL file (admin only)."""
    try:
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise HTTPException(404, f"Group '{group_name}' not found")

    q = Label.select().where(
        (Label.dataset == dataset_id) & (Label.group == group.id)
    )
    if category_filter:
        q = q.where(Label.category == category_filter)

    filename = f"dataset_{dataset_id}_group_{group_name}"
    if category_filter:
        filename += f"_{category_filter}"
    filename += ".jsonl"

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


@router.get("/export/partial-classification")
async def export_partial_classification(
    dataset_id: int,
    group_name: str,
    include_unsorted: bool = True,
    user: User = Depends(require_admin)
):
    """Export partially-classified projects with all samples."""
    try:
        dataset = Dataset.get_by_id(dataset_id)
    except Dataset.DoesNotExist:
        raise HTTPException(404, "Dataset not found")

    try:
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise HTTPException(404, f"Group '{group_name}' not found")

    try:
        DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == dataset_id) &
            (DatasetGroupAssignment.group == group.id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    filename = f"partial_classification_dataset_{dataset_id}_group_{group_name}.jsonl"

    all_samples = Sample.select().where(Sample.dataset == dataset_id).order_by(Sample.id)

    labels_map = {}
    for label in Label.select().where(
        (Label.dataset == dataset_id) & (Label.group == group.id)
    ):
        labels_map[label.sample_id] = label

    def generate_jsonl():
        for sample in all_samples:
            obj = json.loads(sample.payload)

            if sample.id in labels_map:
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
            else:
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
                else:
                    continue

            yield json.dumps(row, ensure_ascii=False) + "\n"

    return StreamingResponse(
        io.StringIO("".join(generate_jsonl())),
        media_type="application/jsonlines",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/export/summary")
async def export_summary(
    dataset_id: int,
    group_name: str,
    user: User = Depends(require_admin)
):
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
        DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == dataset_id) &
            (DatasetGroupAssignment.group == group.id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    filename = f"summary_dataset_{dataset.name}_group_{group_name}.jsonl"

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
                "metadata": {"user_id": label.user_id}
            }
            if label.metadata:
                existing_metadata = json.loads(label.metadata)
                row["metadata"].update(existing_metadata)
            yield json.dumps(row, ensure_ascii=False) + "\n"

    return StreamingResponse(
        io.StringIO("".join(generate_summary())),
        media_type="application/jsonlines",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/export/category")
async def export_by_category(
    dataset_id: int,
    group_name: str,
    category: str,
    user: User = Depends(require_admin)
):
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

    labels = Label.select().where(
        (Label.dataset == dataset_id) &
        (Label.group == group.id) &
        (Label.category == category)
    ).order_by(Label.sample_id)

    def generate_category():
        for label in labels:
            obj = json.loads(label.sample.payload)
            yield json.dumps(obj, ensure_ascii=False) + "\n"

    return StreamingResponse(
        io.StringIO("".join(generate_category())),
        media_type="application/jsonlines",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
