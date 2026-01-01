"""
Progress tracking API routes for Human Sort.

Handles user and group progress tracking for labeling tasks.
"""

from fastapi import APIRouter, Depends

from ..models import User, Sample, Label
from ..auth import get_current_user, require_admin


router = APIRouter()


@router.get("/user")
async def user_progress(dataset_id: int, group_id: int, user: User = Depends(get_current_user)):
    """Get labeling progress for the current user."""
    total = Sample.select().where(Sample.dataset == dataset_id).count()
    my_labels = Label.select().where(
        (Label.dataset == dataset_id) &
        (Label.group == group_id) &
        (Label.user == user)
    ).count()

    return {"total": total, "labeled_by_me": my_labels}


@router.get("/group")
async def group_progress(dataset_id: int, group_id: int, user: User = Depends(require_admin)):
    """Get labeling progress for a group (admin only)."""
    total = Sample.select().where(Sample.dataset == dataset_id).count()
    labeled_samples = (Label
        .select(Label.sample)
        .where((Label.dataset == dataset_id) & (Label.group == group_id))
        .distinct().count())

    return {"total": total, "labeled_samples": labeled_samples}
