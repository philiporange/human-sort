"""
Management utilities for Human Sort projects and users.

Provides functionality for creating projects from JSONL files and automatically
generating users with strong, secure credentials for labeling work.
"""

import json
import secrets
import string
from typing import List, Dict, Tuple, Optional
from .models import User, Group, Dataset, Sample, GroupMembership
from .auth import hash_password


def generate_secure_password(length: int = 12) -> str:
    """
    Generate a secure random password.
    
    Args:
        length: Password length (minimum 8, default 12)
    
    Returns:
        Secure random password string
    """
    if length < 8:
        length = 8
    
    # Use a mix of letters, digits, and safe special characters
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_=+"
    return ''.join(secrets.choice(alphabet) for _ in range(length))


def generate_username(base: str = "labeler") -> str:
    """
    Generate a unique username with random suffix.
    
    Args:
        base: Base username (default "labeler")
    
    Returns:
        Unique username string
    """
    suffix = ''.join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(6))
    return f"{base}_{suffix}"


def create_labeling_users(count: int, group_name: str = "default", base_username: str = "labeler") -> List[Dict]:
    """
    Create multiple users for labeling work with automatic credentials.
    
    Args:
        count: Number of users to create
        group_name: Name of group to add users to (will be created if doesn't exist)
        base_username: Base for generating usernames
    
    Returns:
        List of dictionaries containing user credentials and info
    """
    if count <= 0:
        raise ValueError("Count must be positive")
    
    if count > 100:
        raise ValueError("Cannot create more than 100 users at once")
    
    # Get or create the group
    try:
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        group = Group.create(name=group_name)
    
    created_users = []
    
    for i in range(count):
        # Generate unique username
        attempts = 0
        while attempts < 10:  # Avoid infinite loops
            username = generate_username(base_username)
            email = f"{username}@humansort.local"
            
            # Check if email already exists
            try:
                User.get(User.email == email)
                attempts += 1
                continue  # Try again with different username
            except User.DoesNotExist:
                break  # Good, email is available
        else:
            raise RuntimeError("Failed to generate unique username after 10 attempts")
        
        # Generate secure password
        password = generate_secure_password()
        
        # Create user
        user = User.create(
            email=email,
            password_hash=hash_password(password),
            display_name=f"Labeler {username.split('_')[1]}",
            is_admin=False
        )
        
        # Add user to group
        GroupMembership.create(user=user, group=group)
        
        created_users.append({
            "id": user.id,
            "username": username,
            "email": email,
            "password": password,
            "display_name": user.display_name,
            "group": group_name
        })
    
    return created_users


def create_project_from_jsonl(name: str, jsonl_content: str, description: str = None) -> Tuple[Dataset, int]:
    """
    Create a project (dataset) from JSONL content.
    
    Args:
        name: Project name
        jsonl_content: JSONL file content as string
        description: Optional project description
    
    Returns:
        Tuple of (Dataset object, number of samples created)
    """
    # Validate name
    if not name or not name.strip():
        raise ValueError("Project name cannot be empty")
    
    name = name.strip()
    if len(name) > 100:
        raise ValueError("Project name must be 100 characters or less")
    
    # Check if project name already exists
    try:
        Dataset.get(Dataset.name == name)
        raise ValueError(f"Project with name '{name}' already exists")
    except Dataset.DoesNotExist:
        pass  # Good, name is available
    
    # Create dataset
    dataset = Dataset.create(
        name=name,
        description=description or f"Project: {name}",
        source_filename=f"{name}.jsonl",
        total_samples=0
    )
    
    # Parse JSONL and create samples
    sample_count = 0
    invalid_lines = []
    
    for line_num, line in enumerate(jsonl_content.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        
        try:
            # Validate JSON
            obj = json.loads(line)
            
            # Create sample
            Sample.create(
                dataset=dataset,
                payload=json.dumps(obj, ensure_ascii=False)
            )
            sample_count += 1
            
        except json.JSONDecodeError as e:
            invalid_lines.append((line_num, str(e)))
            continue
    
    # Update total samples count
    dataset.total_samples = sample_count
    dataset.save()
    
    if invalid_lines and len(invalid_lines) > 10:
        # If too many invalid lines, might be a bad file
        raise ValueError(f"Too many invalid JSON lines ({len(invalid_lines)}). Please check your JSONL file format.")
    
    return dataset, sample_count


def assign_project_to_group(project_name: str, group_name: str, mode: str = "ONCE_PER_USER", categories: List[str] = None) -> bool:
    """
    Assign a project to a group for labeling.
    
    Args:
        project_name: Name of the project
        group_name: Name of the group
        mode: Labeling mode ("ONCE_PER_USER" or "ONCE_PER_SAMPLE")
        categories: Classification categories (defaults to ["accept", "reject"])
    
    Returns:
        True if assignment successful, False if already assigned
    """
    from .models import DatasetGroupAssignment
    
    if mode not in ("ONCE_PER_USER", "ONCE_PER_SAMPLE"):
        raise ValueError("Mode must be ONCE_PER_USER or ONCE_PER_SAMPLE")
    
    # Use default categories if not provided
    if categories is None:
        categories = ["accept", "reject"]
    
    # Get project and group
    try:
        project = Dataset.get(Dataset.name == project_name)
    except Dataset.DoesNotExist:
        raise ValueError(f"Project '{project_name}' not found")
    
    try:
        group = Group.get(Group.name == group_name)
    except Group.DoesNotExist:
        raise ValueError(f"Group '{group_name}' not found")
    
    # Check if already assigned
    try:
        DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == project) &
            (DatasetGroupAssignment.group == group)
        )
        return False  # Already assigned
    except DatasetGroupAssignment.DoesNotExist:
        pass
    
    # Create assignment
    DatasetGroupAssignment.create(
        dataset=project,
        group=group,
        mode=mode,
        categories=json.dumps(categories)
    )
    
    return True


def get_project_info(project_name: str) -> Optional[Dict]:
    """
    Get information about a project.
    
    Args:
        project_name: Name of the project
    
    Returns:
        Dictionary with project information or None if not found
    """
    try:
        project = Dataset.get(Dataset.name == project_name)
        
        # Get group assignments
        from .models import DatasetGroupAssignment, Label
        assignments = list(DatasetGroupAssignment.select().where(
            DatasetGroupAssignment.dataset == project
        ))
        
        # Get labeling progress
        total_labels = Label.select().where(Label.dataset == project).count()
        
        return {
            "id": project.id,
            "name": project.name,
            "description": project.description,
            "total_samples": project.total_samples,
            "total_labels": total_labels,
            "assignments": [
                {
                    "group_id": assignment.group.id,
                    "group_name": assignment.group.name,
                    "mode": assignment.mode,
                    "categories": json.loads(assignment.categories) if assignment.categories else ["accept", "reject"]
                }
                for assignment in assignments
            ]
        }
    
    except Dataset.DoesNotExist:
        return None


def list_projects() -> List[Dict]:
    """
    List all projects with basic information.
    
    Returns:
        List of project information dictionaries
    """
    projects = []
    
    for project in Dataset.select():
        info = get_project_info(project.name)
        if info:
            projects.append(info)
    
    return projects


def print_user_credentials(users: List[Dict]) -> None:
    """
    Print user credentials in a formatted table.
    
    Args:
        users: List of user credential dictionaries
    """
    if not users:
        print("No users to display.")
        return
    
    print("\n" + "=" * 80)
    print("🚀 GENERATED USER CREDENTIALS")
    print("=" * 80)
    print(f"{'Username':<20} {'Email':<30} {'Password':<15} {'Group':<15}")
    print("-" * 80)
    
    for user in users:
        print(f"{user['username']:<20} {user['email']:<30} {user['password']:<15} {user['group']:<15}")
    
    print("=" * 80)
    print("⚠️  IMPORTANT: Save these credentials! They cannot be recovered.")
    print("=" * 80)