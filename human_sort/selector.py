"""
Sample selection logic for Human Sort labeling modes.

Implements the core algorithm for selecting the next sample for a user to label,
supporting two assignment modes:
- ONCE_PER_USER: Each user labels every sample once
- ONCE_PER_SAMPLE: Each sample gets labeled once by any user

Uses cursor-based pagination to help users resume from where they left off
and avoid race conditions when multiple users are labeling simultaneously.
"""

from peewee import fn
from .models import Sample, Label, Cursor, DatasetGroupAssignment

def next_sample_for(user, dataset, group, mode):
    """
    Find the next sample for a user to label in a dataset/group with given mode.
    
    Args:
        user: User object
        dataset: Dataset object  
        group: Group object
        mode: "ONCE_PER_USER" or "ONCE_PER_SAMPLE"
        
    Returns:
        Sample object to label next, or None if all done
    """
    # Try to resume from cursor by ID ordering
    # Query IDs > last_index first, then wrap to start if needed
    last_idx = -1
    try:
        cur = Cursor.get(
            Cursor.user == user, 
            Cursor.dataset == dataset, 
            Cursor.group == group
        )
        last_idx = cur.last_index
    except Cursor.DoesNotExist:
        cur = None

    base = Sample.select().where(Sample.dataset == dataset).order_by(Sample.id)

    def pick(query):
        """Find first available sample in query based on mode constraints."""
        for s in query:
            if mode == "ONCE_PER_USER":
                # Check if this user already labeled this sample
                exists = Label.select().where(
                    (Label.sample == s) & (Label.user == user)
                ).exists()
                if not exists: 
                    return s
            elif mode == "ONCE_PER_SAMPLE":
                # Check if any user already labeled this sample
                exists_any = Label.select().where(Label.sample == s).exists()
                if not exists_any:
                    return s
        return None

    # First try samples with ID > last_index (resume from cursor)
    q1 = base.where(Sample.id > last_idx)
    s = pick(q1)
    
    # If nothing found after cursor, wrap around to beginning
    if s is None:
        s = pick(base)
    
    # Update cursor to track progress
    if s and cur:
        cur.last_index = s.id
        cur.save()
    elif s and not cur:
        Cursor.create(user=user, dataset=dataset, group=group, last_index=s.id)
    
    return s