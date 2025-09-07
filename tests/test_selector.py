"""
Tests for Human Sort sample selection logic.
"""

import pytest
import json
from peewee import SqliteDatabase
from src.human_sort.models import (
    User, Group, Dataset, Sample, Label, Cursor
)
from src.human_sort.selector import next_sample_for
from src.human_sort.auth import hash_password

# Use an in-memory database for testing
test_db = SqliteDatabase(':memory:')

@pytest.fixture
def setup_test_db():
    """Setup test database with test data."""
    models = [User, Group, Dataset, Sample, Label, Cursor]
    
    for model in models:
        model.bind(test_db)
    
    with test_db:
        test_db.create_tables(models)
        
        # Create test user
        user = User.create(
            email="test@example.com",
            password_hash=hash_password("password123"),
            display_name="Test User"
        )
        
        # Create test group
        group = Group.create(name="Test Group")
        
        # Create test dataset
        dataset = Dataset.create(
            name="Test Dataset",
            source_filename="test.jsonl",
            total_samples=3
        )
        
        # Create test samples
        Sample.create(dataset=dataset, payload='{"id": 1, "text": "First sample"}')
        Sample.create(dataset=dataset, payload='{"id": 2, "text": "Second sample"}')
        Sample.create(dataset=dataset, payload='{"id": 3, "text": "Third sample"}')
        
        yield {
            'user': user,
            'group': group,
            'dataset': dataset,
            'db': test_db
        }
        
        test_db.drop_tables(models)


def test_once_per_user_mode(setup_test_db):
    """Test ONCE_PER_USER mode selection."""
    data = setup_test_db
    user = data['user']
    group = data['group']
    dataset = data['dataset']
    
    # Should return first sample when no labels exist
    sample = next_sample_for(user, dataset, group, "ONCE_PER_USER")
    assert sample is not None
    assert json.loads(sample.payload)['id'] == 1
    
    # Create label for first sample
    Label.create(
        sample=sample,
        user=user,
        dataset=dataset,
        group=group,
        category="positive"
    )
    
    # Should return second sample now
    next_sample = next_sample_for(user, dataset, group, "ONCE_PER_USER")
    assert next_sample is not None
    assert json.loads(next_sample.payload)['id'] == 2


def test_once_per_sample_mode(setup_test_db):
    """Test ONCE_PER_SAMPLE mode selection."""
    data = setup_test_db
    user = data['user']
    group = data['group']
    dataset = data['dataset']
    
    # Should return first sample when no labels exist
    sample = next_sample_for(user, dataset, group, "ONCE_PER_SAMPLE")
    assert sample is not None
    assert json.loads(sample.payload)['id'] == 1
    
    # Create label for first sample
    Label.create(
        sample=sample,
        user=user,
        dataset=dataset,
        group=group,
        category="positive"
    )
    
    # Should return second sample (first is now labeled by someone)
    next_sample = next_sample_for(user, dataset, group, "ONCE_PER_SAMPLE")
    assert next_sample is not None
    assert json.loads(next_sample.payload)['id'] == 2


def test_no_samples_available(setup_test_db):
    """Test when no samples are available."""
    data = setup_test_db
    user = data['user']
    group = data['group']
    dataset = data['dataset']
    
    # Label all samples for ONCE_PER_SAMPLE mode
    for sample in Sample.select().where(Sample.dataset == dataset):
        Label.create(
            sample=sample,
            user=user,
            dataset=dataset,
            group=group,
            category="positive"
        )
    
    # Should return None when all samples are labeled
    result = next_sample_for(user, dataset, group, "ONCE_PER_SAMPLE")
    assert result is None


def test_cursor_functionality(setup_test_db):
    """Test cursor tracking functionality."""
    data = setup_test_db
    user = data['user']
    group = data['group']
    dataset = data['dataset']
    
    # Get first sample - should create cursor
    sample = next_sample_for(user, dataset, group, "ONCE_PER_USER")
    assert sample is not None
    
    # Check cursor was created
    cursor = Cursor.get(
        Cursor.user == user,
        Cursor.dataset == dataset,
        Cursor.group == group
    )
    assert cursor.last_index == sample.id