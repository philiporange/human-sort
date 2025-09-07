"""
Tests for Human Sort management functionality.
"""

import pytest
import tempfile
import os
from peewee import SqliteDatabase
from src.human_sort.models import (
    User, Group, GroupMembership, Dataset, Sample, Label, 
    DatasetGroupAssignment, Cursor
)
from src.human_sort.management import (
    generate_secure_password, generate_username, create_labeling_users,
    create_project_from_jsonl, assign_project_to_group, get_project_info,
    list_projects
)

# Use an in-memory database for testing
test_db = SqliteDatabase(':memory:')

@pytest.fixture
def setup_test_db():
    """Setup test database with all tables."""
    models = [User, Group, GroupMembership, Dataset, Sample, Label, 
              DatasetGroupAssignment, Cursor]
    
    for model in models:
        model.bind(test_db)
    
    with test_db:
        test_db.create_tables(models)
        yield test_db
        test_db.drop_tables(models)


def test_generate_secure_password():
    """Test secure password generation."""
    password = generate_secure_password()
    assert len(password) >= 12
    assert isinstance(password, str)
    
    # Test custom length
    password_8 = generate_secure_password(8)
    assert len(password_8) >= 8
    
    # Test minimum length enforcement
    password_short = generate_secure_password(4)
    assert len(password_short) >= 8


def test_generate_username():
    """Test username generation."""
    username = generate_username()
    assert username.startswith("labeler_")
    assert len(username.split("_")[1]) == 6
    
    # Test custom base
    custom_username = generate_username("tester")
    assert custom_username.startswith("tester_")


def test_create_labeling_users(setup_test_db):
    """Test creating multiple users for labeling."""
    users = create_labeling_users(count=3, group_name="test_group")
    
    assert len(users) == 3
    
    # Check user structure
    for user in users:
        assert "id" in user
        assert "username" in user
        assert "email" in user
        assert "password" in user
        assert "display_name" in user
        assert "group" in user
        assert user["group"] == "test_group"
    
    # Check users were created in database
    assert User.select().count() == 3
    
    # Check group was created
    group = Group.get(Group.name == "test_group")
    assert group is not None
    
    # Check group memberships
    assert GroupMembership.select().count() == 3


def test_create_project_from_jsonl(setup_test_db):
    """Test creating project from JSONL content."""
    jsonl_content = '''{"id": 1, "text": "Hello world"}
{"id": 2, "text": "Goodbye world"}
{"id": 3, "text": "Test sample"}'''
    
    project, sample_count = create_project_from_jsonl(
        name="test_project",
        jsonl_content=jsonl_content,
        description="A test project"
    )
    
    assert project.name == "test_project"
    assert project.description == "A test project"
    assert sample_count == 3
    assert project.total_samples == 3
    
    # Check samples were created
    samples = list(Sample.select().where(Sample.dataset == project))
    assert len(samples) == 3


def test_create_project_invalid_json(setup_test_db):
    """Test project creation with invalid JSON lines."""
    jsonl_content = '''{"id": 1, "text": "Valid line"}
invalid json line
{"id": 2, "text": "Another valid line"}'''
    
    project, sample_count = create_project_from_jsonl(
        name="test_project",
        jsonl_content=jsonl_content
    )
    
    # Should only create 2 samples (skipping invalid line)
    assert sample_count == 2
    assert project.total_samples == 2


def test_create_project_duplicate_name(setup_test_db):
    """Test creating project with duplicate name."""
    Dataset.create(name="existing_project", source_filename="test.jsonl")
    
    with pytest.raises(ValueError, match="already exists"):
        create_project_from_jsonl(
            name="existing_project",
            jsonl_content='{"test": "data"}'
        )


def test_assign_project_to_group(setup_test_db):
    """Test assigning project to group."""
    # Create test data
    project = Dataset.create(name="test_project", source_filename="test.jsonl")
    group = Group.create(name="test_group")
    
    success = assign_project_to_group(
        project_name="test_project",
        group_name="test_group",
        mode="ONCE_PER_USER"
    )
    
    assert success is True
    
    # Check assignment was created
    assignment = DatasetGroupAssignment.get(
        (DatasetGroupAssignment.dataset == project) &
        (DatasetGroupAssignment.group == group)
    )
    assert assignment.mode == "ONCE_PER_USER"
    
    # Test duplicate assignment
    success2 = assign_project_to_group(
        project_name="test_project",
        group_name="test_group",
        mode="ONCE_PER_USER"
    )
    assert success2 is False


def test_assign_nonexistent_project(setup_test_db):
    """Test assigning nonexistent project."""
    with pytest.raises(ValueError, match="not found"):
        assign_project_to_group(
            project_name="nonexistent",
            group_name="test_group"
        )


def test_get_project_info(setup_test_db):
    """Test getting project information."""
    # Create test data
    project = Dataset.create(
        name="test_project", 
        source_filename="test.jsonl",
        total_samples=5,
        description="Test description"
    )
    group = Group.create(name="test_group")
    
    DatasetGroupAssignment.create(
        dataset=project,
        group=group,
        mode="ONCE_PER_USER"
    )
    
    # Add some samples and labels
    sample = Sample.create(dataset=project, payload='{"test": "data"}')
    user = User.create(
        email="test@test.com",
        password_hash="hash",
        display_name="Test User"
    )
    Label.create(
        sample=sample,
        user=user,
        dataset=project,
        group=group,
        category="positive"
    )
    
    info = get_project_info("test_project")
    
    assert info is not None
    assert info["name"] == "test_project"
    assert info["description"] == "Test description"
    assert info["total_samples"] == 5
    assert info["total_labels"] == 1
    assert len(info["assignments"]) == 1
    assert info["assignments"][0]["group_name"] == "test_group"
    assert info["assignments"][0]["mode"] == "ONCE_PER_USER"


def test_get_project_info_nonexistent(setup_test_db):
    """Test getting info for nonexistent project."""
    info = get_project_info("nonexistent")
    assert info is None


def test_list_projects(setup_test_db):
    """Test listing all projects."""
    # Create test projects
    project1 = Dataset.create(name="project1", source_filename="test1.jsonl", total_samples=3)
    project2 = Dataset.create(name="project2", source_filename="test2.jsonl", total_samples=5)
    
    projects = list_projects()
    
    assert len(projects) == 2
    
    project_names = [p["name"] for p in projects]
    assert "project1" in project_names
    assert "project2" in project_names


def test_create_users_validation_errors():
    """Test user creation validation errors."""
    with pytest.raises(ValueError, match="Count must be positive"):
        create_labeling_users(count=0)
    
    with pytest.raises(ValueError, match="Cannot create more than 100"):
        create_labeling_users(count=101)