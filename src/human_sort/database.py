"""
Database initialization and setup for Human Sort.

Handles database table creation, migrations, and initial data setup.
Provides utilities for database health checks and cleanup.
"""

import os
import secrets
import string
from .models import (
    db, User, Group, GroupMembership, Dataset, Sample, Label, 
    DatasetGroupAssignment, Cursor
)
from .auth import hash_password

def init_database():
    """
    Initialize the database by creating all tables.
    
    Returns:
        bool: True if initialization successful, False otherwise
    """
    try:
        with db:
            db.create_tables([
                User, Group, GroupMembership, Dataset, DatasetGroupAssignment, 
                Sample, Label, Cursor
            ])
        return True
    except Exception as e:
        print(f"Error initializing database: {e}")
        return False

def create_default_admin():
    """
    Create a default admin user if no users exist, and ensure default group exists.
    
    Returns:
        tuple: (User object, password) if created, (None, None) if not needed
    """
    try:
        # Check if any users exist
        if User.select().count() == 0:
            # Create default group if it doesn't exist
            default_group, created = Group.get_or_create(name="default")
            
            # Generate a secure random password
            alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
            password = ''.join(secrets.choice(alphabet) for _ in range(12))
            
            # Create default admin
            admin = User.create(
                email="admin@example.com",
                password_hash=hash_password(password),
                display_name="Default Admin",
                is_admin=True
            )
            
            # Add admin to default group
            GroupMembership.create(user=admin, group=default_group)
            
            return admin, password
        return None, None
    except Exception as e:
        print(f"Error creating default admin: {e}")
        return None, None

def print_admin_credentials(admin, password):
    """
    Print admin credentials in a formatted way.
    
    Args:
        admin: User object for the admin
        password: Plain text password to display
    """
    print("=" * 60)
    print("🚀 HUMAN SORT - DEFAULT ADMIN CREATED")
    print("=" * 60)
    print(f"Email:    {admin.email}")
    print(f"Password: {password}")
    print(f"Groups:   default")
    print("=" * 60)
    print("⚠️  IMPORTANT: Save these credentials and change the password!")
    print("=" * 60)

def setup_directories():
    """
    Create necessary directories for uploads and exports.
    
    Returns:
        dict: Paths to created directories
    """
    base_dir = os.path.expanduser("~/.human_sort")
    uploads_dir = os.path.join(base_dir, "uploads")
    exports_dir = os.path.join(base_dir, "exports")
    
    os.makedirs(uploads_dir, exist_ok=True)
    os.makedirs(exports_dir, exist_ok=True)
    
    return {
        "base": base_dir,
        "uploads": uploads_dir,
        "exports": exports_dir
    }

def migrate_add_categories_column():
    """
    Add categories column to DatasetGroupAssignment table if it doesn't exist.
    This migration adds support for configurable classification categories.
    
    Returns:
        bool: True if migration successful or not needed, False otherwise
    """
    try:
        with db:
            # Check if the categories column already exists
            cursor = db.execute_sql("PRAGMA table_info(datasetgroupassignment)")
            columns = [column[1] for column in cursor.fetchall()]
            
            if 'categories' not in columns:
                # Add the categories column with default value
                db.execute_sql('ALTER TABLE datasetgroupassignment ADD COLUMN categories TEXT DEFAULT \'["accept", "reject"]\'')
                
                # Update existing assignments to have default categories
                db.execute_sql('UPDATE datasetgroupassignment SET categories = \'["accept", "reject"]\' WHERE categories IS NULL OR categories = ""')
                
                print("✓ Added categories column to DatasetGroupAssignment table")
            
        return True
    except Exception as e:
        print(f"Error migrating categories column: {e}")
        return False

def initialize_application():
    """
    Full application initialization - database, directories, and default admin.
    
    Returns:
        dict: Status of initialization steps
    """
    result = {
        "database": False,
        "directories": False,
        "admin_created": False,
        "admin_credentials": None,
        "migrations": False
    }
    
    # Setup directories
    try:
        setup_directories()
        result["directories"] = True
    except Exception as e:
        print(f"Error setting up directories: {e}")
    
    # Initialize database
    result["database"] = init_database()
    
    # Run migrations
    result["migrations"] = migrate_add_categories_column()
    
    # Create default admin if needed
    admin, password = create_default_admin()
    if admin and password:
        result["admin_created"] = True
        result["admin_credentials"] = (admin.email, password)
        print_admin_credentials(admin, password)
    
    return result

def check_database_health():
    """
    Check if database is accessible and tables exist.
    
    Returns:
        dict: Health check results
    """
    health = {
        "database_accessible": False,
        "tables_exist": False,
        "user_count": 0
    }
    
    try:
        # Test database connection
        with db:
            health["database_accessible"] = True
            
            # Check if core tables exist
            if User.table_exists():
                health["tables_exist"] = True
                health["user_count"] = User.select().count()
                
    except Exception as e:
        print(f"Database health check failed: {e}")
    
    return health