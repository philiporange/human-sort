"""
Tests for Human Sort models.
"""

import pytest
import tempfile
import os
from peewee import SqliteDatabase
from src.human_sort.models import (
    User, Group, GroupMembership, Dataset, Sample, Label, 
    DatasetGroupAssignment, Cursor
)
from src.human_sort.auth import hash_password

# Use an in-memory database for testing
test_db = SqliteDatabase(':memory:')

@pytest.fixture
def setup_test_db():
    """Setup test database with all tables."""
    # Bind models to test database
    models = [User, Group, GroupMembership, Dataset, Sample, Label, 
              DatasetGroupAssignment, Cursor]
    
    for model in models:
        model.bind(test_db)
    
    with test_db:
        test_db.create_tables(models)
        yield test_db
        test_db.drop_tables(models)


def test_user_creation(setup_test_db):
    """Test creating a user."""
    user = User.create(
        email="test@example.com",
        password_hash=hash_password("password123"),
        display_name="Test User",
        is_admin=False
    )
    
    assert user.email == "test@example.com"
    assert user.display_name == "Test User"
    assert user.is_admin == False
    assert user.id is not None


def test_group_creation(setup_test_db):
    """Test creating a group."""
    group = Group.create(name="Test Group")
    
    assert group.name == "Test Group"
    assert group.id is not None


def test_group_membership(setup_test_db):
    """Test adding user to group."""
    user = User.create(
        email="test@example.com",
        password_hash=hash_password("password123"),
        display_name="Test User"
    )
    
    group = Group.create(name="Test Group")
    
    membership = GroupMembership.create(user=user, group=group)
    
    assert membership.user == user
    assert membership.group == group


def test_dataset_creation(setup_test_db):
    """Test creating a dataset."""
    dataset = Dataset.create(
        name="Test Dataset",
        description="A test dataset",
        source_filename="test.jsonl",
        total_samples=10
    )
    
    assert dataset.name == "Test Dataset"
    assert dataset.description == "A test dataset"
    assert dataset.total_samples == 10


def test_sample_creation(setup_test_db):
    """Test creating a sample."""
    dataset = Dataset.create(
        name="Test Dataset",
        source_filename="test.jsonl"
    )
    
    sample = Sample.create(
        dataset=dataset,
        payload='{"text": "Hello world"}'
    )
    
    assert sample.dataset == dataset
    assert sample.payload == '{"text": "Hello world"}'


def test_label_creation(setup_test_db):
    """Test creating a label."""
    user = User.create(
        email="test@example.com",
        password_hash=hash_password("password123"),
        display_name="Test User"
    )
    
    group = Group.create(name="Test Group")
    
    dataset = Dataset.create(
        name="Test Dataset",
        source_filename="test.jsonl"
    )
    
    sample = Sample.create(
        dataset=dataset,
        payload='{"text": "Hello world"}'
    )
    
    label = Label.create(
        sample=sample,
        user=user,
        dataset=dataset,
        group=group,
        category="positive"
    )
    
    assert label.sample == sample
    assert label.user == user
    assert label.category == "positive"


def test_dataset_group_assignment(setup_test_db):
    """Test dataset group assignment."""
    group = Group.create(name="Test Group")
    dataset = Dataset.create(
        name="Test Dataset",
        source_filename="test.jsonl"
    )
    
    assignment = DatasetGroupAssignment.create(
        dataset=dataset,
        group=group,
        mode="ONCE_PER_USER"
    )
    
    assert assignment.dataset == dataset
    assert assignment.group == group
    assert assignment.mode == "ONCE_PER_USER"