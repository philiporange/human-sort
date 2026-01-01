"""
Database models for Human Sort using Peewee ORM with SQLite backend.

Defines the data model for:
- Users with admin/user roles and session-based authentication
- Groups for organizing users
- Datasets containing samples from uploaded JSONL files
- Assignment system linking datasets to groups with different labeling modes
- Labels tracking user responses to samples
- Cursor system for resuming labeling progress

The system supports two labeling modes:
- ONCE_PER_USER: Each user labels every sample once
- ONCE_PER_SAMPLE: Each sample is labeled once by any user
"""

from datetime import datetime
from peewee import (
    SqliteDatabase, Model, AutoField, CharField, DateTimeField,
    BooleanField, ForeignKeyField, TextField, IntegerField
)

from .config import DATABASE_PATH


db = SqliteDatabase(str(DATABASE_PATH), pragmas={
    'journal_mode': 'wal',
    'cache_size': -1024 * 64,
    'foreign_keys': 1,
    'synchronous': 0
})


class BaseModel(Model):
    """Base model with common fields and database binding."""
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def save(self, *args, **kwargs):
        self.updated_at = datetime.utcnow()
        return super().save(*args, **kwargs)

    class Meta:
        database = db


class User(BaseModel):
    """User account."""
    id = AutoField()
    email = CharField(unique=True, index=True)
    password_hash = CharField()
    is_admin = BooleanField(default=False)
    display_name = CharField()


class Session(BaseModel):
    """Active session with expiration."""
    session_id = CharField(primary_key=True, max_length=64)
    user = ForeignKeyField(User, backref='sessions', on_delete='CASCADE')
    expires_at = DateTimeField()
    ip_address = CharField(max_length=45, null=True)
    user_agent = TextField(null=True)


class Group(BaseModel):
    """Group for organizing users."""
    id = AutoField()
    name = CharField(unique=True)


class GroupMembership(BaseModel):
    """User membership in a group."""
    id = AutoField()
    user = ForeignKeyField(User, backref='memberships', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='memberships', on_delete='CASCADE')

    class Meta:
        indexes = (
            (('user', 'group'), True),
        )


class Dataset(BaseModel):
    """Dataset containing samples from JSONL file."""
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
    categories = TextField(default='["accept", "reject"]')

    class Meta:
        indexes = (
            (('dataset', 'group'), True),
        )


class Sample(BaseModel):
    """Individual sample from a dataset."""
    id = AutoField()
    dataset = ForeignKeyField(Dataset, backref='samples', on_delete='CASCADE', index=True)
    payload = TextField()


class Label(BaseModel):
    """User's label for a sample."""
    id = AutoField()
    sample = ForeignKeyField(Sample, backref='labels', on_delete='CASCADE', index=True)
    user = ForeignKeyField(User, backref='labels', on_delete='CASCADE', index=True)
    dataset = ForeignKeyField(Dataset, backref='labels', on_delete='CASCADE', index=True)
    group = ForeignKeyField(Group, backref='labels', on_delete='CASCADE', index=True)
    category = CharField()
    metadata = TextField(null=True)

    class Meta:
        indexes = (
            (('sample', 'user'), True),
        )


class Cursor(BaseModel):
    """Tracks user's progress cursor per (dataset, group) for resume functionality."""
    id = AutoField()
    user = ForeignKeyField(User, backref='cursors', on_delete='CASCADE')
    dataset = ForeignKeyField(Dataset, backref='cursors', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='cursors', on_delete='CASCADE')
    last_index = IntegerField(default=-1)

    class Meta:
        indexes = (
            (('user', 'dataset', 'group'), True),
        )


def init_db():
    """Initialize database tables."""
    db.connect(reuse_if_open=True)
    db.create_tables([
        User, Session, Group, GroupMembership, Dataset,
        DatasetGroupAssignment, Sample, Label, Cursor
    ], safe=True)


init_db()
