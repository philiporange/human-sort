"""
Database initialization and setup for Human Sort.

Handles database table creation, migrations, and initial data setup.
"""

import secrets
import string

from .config import DATA_DIR, UPLOADS_DIR, EXPORTS_DIR
from .models import (
    db, User, Group, GroupMembership, Dataset, Sample, Label,
    DatasetGroupAssignment, Cursor, Session
)
from .auth import hash_password


def init_database():
    """Initialize the database by creating all tables."""
    try:
        with db:
            db.create_tables([
                User, Session, Group, GroupMembership, Dataset,
                DatasetGroupAssignment, Sample, Label, Cursor
            ])
        return True
    except Exception as e:
        print(f"Error initializing database: {e}")
        return False


def create_default_admin():
    """Create a default admin user if no users exist."""
    try:
        if User.select().count() == 0:
            default_group, _ = Group.get_or_create(name="default")

            alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
            password = ''.join(secrets.choice(alphabet) for _ in range(12))

            admin = User.create(
                email="admin@example.com",
                password_hash=hash_password(password),
                display_name="Default Admin",
                is_admin=True
            )

            GroupMembership.create(user=admin, group=default_group)
            return admin, password
        return None, None
    except Exception as e:
        print(f"Error creating default admin: {e}")
        return None, None


def print_admin_credentials(admin, password):
    """Print admin credentials."""
    print("=" * 60)
    print("HUMAN SORT - DEFAULT ADMIN CREATED")
    print("=" * 60)
    print(f"Email:    {admin.email}")
    print(f"Password: {password}")
    print(f"Groups:   default")
    print("=" * 60)
    print("IMPORTANT: Save these credentials and change the password!")
    print("=" * 60)


def setup_directories():
    """Create necessary directories."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    return {
        "base": str(DATA_DIR),
        "uploads": str(UPLOADS_DIR),
        "exports": str(EXPORTS_DIR)
    }


def migrate_add_categories_column():
    """Add categories column to DatasetGroupAssignment if missing."""
    try:
        with db:
            cursor = db.execute_sql("PRAGMA table_info(datasetgroupassignment)")
            columns = [column[1] for column in cursor.fetchall()]

            if 'categories' not in columns:
                db.execute_sql(
                    'ALTER TABLE datasetgroupassignment ADD COLUMN '
                    'categories TEXT DEFAULT \'["accept", "reject"]\''
                )
                db.execute_sql(
                    'UPDATE datasetgroupassignment SET categories = '
                    '\'["accept", "reject"]\' WHERE categories IS NULL OR categories = ""'
                )
        return True
    except Exception as e:
        print(f"Error migrating categories column: {e}")
        return False


def initialize_application():
    """Full application initialization."""
    result = {
        "database": False,
        "directories": False,
        "admin_created": False,
        "admin_credentials": None,
        "migrations": False
    }

    try:
        setup_directories()
        result["directories"] = True
    except Exception as e:
        print(f"Error setting up directories: {e}")

    result["database"] = init_database()
    result["migrations"] = migrate_add_categories_column()

    admin, password = create_default_admin()
    if admin and password:
        result["admin_created"] = True
        result["admin_credentials"] = (admin.email, password)
        print_admin_credentials(admin, password)

    return result


def check_database_health():
    """Check if database is accessible and tables exist."""
    health = {
        "database_accessible": False,
        "tables_exist": False,
        "user_count": 0
    }

    try:
        with db:
            health["database_accessible"] = True
            if User.table_exists():
                health["tables_exist"] = True
                health["user_count"] = User.select().count()
    except Exception as e:
        print(f"Database health check failed: {e}")

    return health
