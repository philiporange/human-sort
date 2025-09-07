"""
Labeling API routes for Human Sort.

Handles the core labeling workflow including fetching next samples
and submitting labels for users.
"""

import json
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, validator, Field
from peewee import IntegrityError

from src.human_sort.models import (
    User, GroupMembership, Dataset, Sample, Label, DatasetGroupAssignment
)
from src.human_sort.auth import get_current_user
from src.human_sort.selector import next_sample_for

router = APIRouter()

class SubmitLabelBody(BaseModel):
    sample_id: int = Field(gt=0, description="Sample ID must be positive")
    dataset_id: int = Field(gt=0, description="Dataset ID must be positive")
    group_id: int = Field(gt=0, description="Group ID must be positive")
    category: str = Field(min_length=1, max_length=50)
    metadata: Optional[dict] = None
    
    @validator('category')
    def validate_category(cls, v):
        if not v.strip():
            raise ValueError('Category cannot be empty')
        return v.strip()

@router.get("/next")
def get_next_sample(dataset_id: int, group_id: int, user: User = Depends(get_current_user)):
    """Get the next sample for a user to label."""
    # Authorization: user must be in group & group has assignment
    try:
        GroupMembership.get(
            GroupMembership.user == user, 
            GroupMembership.group == group_id
        )
    except GroupMembership.DoesNotExist:
        raise HTTPException(403, "Not in this group")

    try:
        assignment = DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == dataset_id) & 
            (DatasetGroupAssignment.group == group_id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    dataset = Dataset.get_by_id(dataset_id)
    sample = next_sample_for(user, dataset, assignment.group, assignment.mode)
    
    if not sample:
        return {"done": True}

    payload = json.loads(sample.payload)
    categories = json.loads(assignment.categories) if assignment.categories else ["accept", "reject"]
    
    return {
        "done": False,
        "sample": {
            "id": sample.id,
            "payload": payload
        },
        "mode": assignment.mode,
        "categories": categories
    }

@router.post("/submit")
def submit_label(body: SubmitLabelBody, user: User = Depends(get_current_user)):
    """Submit a label for a sample."""
    # Authorization: user must be in group
    try:
        GroupMembership.get(
            GroupMembership.user == user, 
            GroupMembership.group == body.group_id
        )
    except GroupMembership.DoesNotExist:
        raise HTTPException(403, "Not in this group")
    
    # Check assignment/mode
    try:
        assignment = DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == body.dataset_id) & 
            (DatasetGroupAssignment.group == body.group_id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    sample = Sample.get_by_id(body.sample_id)
    if sample.dataset_id != body.dataset_id:
        raise HTTPException(400, "Sample does not belong to dataset")

    # ONCE_PER_SAMPLE: prevent multiple labels for the same sample
    if assignment.mode == "ONCE_PER_SAMPLE":
        exists_any = Label.select().where(Label.sample == sample).exists()
        if exists_any:
            raise HTTPException(409, "Sample already labeled")

    try:
        Label.create(
            sample=sample, 
            user=user, 
            dataset=body.dataset_id, 
            group=body.group_id,
            category=body.category, 
            metadata=json.dumps(body.metadata) if body.metadata else None
        )
    except IntegrityError:
        # Label already exists for this (user, sample)
        raise HTTPException(409, "You already labeled this sample")

    return {"ok": True}