"""
Database models for Human Sort - a human-in-the-loop data labeling web application.

This module defines the data model using Peewee ORM with SQLite backend:
- Users with admin/user roles and JWT authentication
- Groups for organizing users
- Datasets containing samples from uploaded JSONL files
- Assignment system linking datasets to groups with different labeling modes
- Labels tracking user responses to samples
- Cursor system for resuming labeling progress

The system supports two labeling modes:
- ONCE_PER_USER: Each user labels every sample once
- ONCE_PER_SAMPLE: Each sample is labeled once by any user
"""

import os
from datetime import datetime
from peewee import (
    SqliteDatabase, Model, AutoField, CharField, DateTimeField,
    BooleanField, ForeignKeyField, TextField, IntegerField
)

# Database stored in user's home directory
db_path = os.path.expanduser("~/.human_sort/humansort.db")
os.makedirs(os.path.dirname(db_path), exist_ok=True)

db = SqliteDatabase(db_path, pragmas={
    'journal_mode': 'wal',
    'cache_size': -1024 * 64,  # 64MB
    'foreign_keys': 1,
    'synchronous': 0
})

class BaseModel(Model):
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def save(self, *args, **kwargs):
        self.updated_at = datetime.utcnow()
        return super().save(*args, **kwargs)

    class Meta:
        database = db

class User(BaseModel):
    id = AutoField()
    email = CharField(unique=True, index=True)
    password_hash = CharField()
    is_admin = BooleanField(default=False)
    display_name = CharField()

class Group(BaseModel):
    id = AutoField()
    name = CharField(unique=True)

class GroupMembership(BaseModel):
    id = AutoField()
    user = ForeignKeyField(User, backref='memberships', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='memberships', on_delete='CASCADE')

    class Meta:
        indexes = (
            (('user', 'group'), True),  # True means unique
        )

class Dataset(BaseModel):
    id = AutoField()
    name = CharField(unique=True)
    description = TextField(null=True)
    source_filename = CharField()
    total_samples = IntegerField(default=0)

class DatasetGroupAssignment(BaseModel):
    """
    Links datasets to groups with labeling mode and classification categories.
    mode: ONCE_PER_USER, ONCE_PER_SAMPLE
    categories: JSON array of category options (defaults to ["accept", "reject"])
    """
    id = AutoField()
    dataset = ForeignKeyField(Dataset, backref='assignments', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='assignments', on_delete='CASCADE')
    mode = CharField()
    categories = TextField(default='["accept", "reject"]')  # JSON array of category names
    
    class Meta:
        indexes = (
            (('dataset', 'group'), True),  # True means unique
        )

class Sample(BaseModel):
    id = AutoField()
    dataset = ForeignKeyField(Dataset, backref='samples', on_delete='CASCADE', index=True)
    # Original JSON object serialized as text (parsed on demand)
    payload = TextField()

class Label(BaseModel):
    id = AutoField()
    sample = ForeignKeyField(Sample, backref='labels', on_delete='CASCADE', index=True)
    user = ForeignKeyField(User, backref='labels', on_delete='CASCADE', index=True)
    dataset = ForeignKeyField(Dataset, backref='labels', on_delete='CASCADE', index=True)
    group = ForeignKeyField(Group, backref='labels', on_delete='CASCADE', index=True)
    category = CharField()  # e.g., "left", "right", or any string
    metadata = TextField(null=True)  # Optional per-label info as JSON
    
    class Meta:
        indexes = (
            (('sample', 'user'), True),  # True means unique - at most one label per user per sample
        )

class Cursor(BaseModel):
    """
    Tracks user's progress cursor per (dataset, group).
    Helps users resume where they left off for better UX.
    """
    id = AutoField()
    user = ForeignKeyField(User, backref='cursors', on_delete='CASCADE')
    dataset = ForeignKeyField(Dataset, backref='cursors', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='cursors', on_delete='CASCADE')
    # Simple integer index among ordered sample IDs
    last_index = IntegerField(default=-1)
    
    class Meta:
        indexes = (
            (('user', 'dataset', 'group'), True),  # True means unique
        )