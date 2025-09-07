"""
Command line interface for Human Sort.

Provides CLI commands to manage the Human Sort application including
starting the server, checking database status, and creating admin users.
"""

import sys
import os
import argparse
import subprocess
from .database import initialize_application, check_database_health, create_default_admin, print_admin_credentials
from .management import (
    create_labeling_users, create_project_from_jsonl, assign_project_to_group,
    get_project_info, list_projects, print_user_credentials
)


def start_server(args):
    """Start the Human Sort web server."""
    # Get the project root directory (where main.py is located)
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    main_py = os.path.join(project_root, "main.py")
    
    if not os.path.exists(main_py):
        print("Error: main.py not found. Please run from the project directory.")
        sys.exit(1)
    
    host = args.host or "0.0.0.0"
    port = args.port or 8000
    
    print("Starting Human Sort server...")
    print(f"Project root: {project_root}")
    print(f"Server will be available at http://localhost:{port}")
    
    # Change to project directory and run uvicorn
    os.chdir(project_root)
    cmd = [sys.executable, "-m", "uvicorn", "main:app", 
           "--host", host, "--port", str(port)]
    
    if args.reload:
        cmd.append("--reload")
        
    subprocess.run(cmd)


def init_db(args):
    """Initialize the database and application."""
    print("Initializing Human Sort application...")
    result = initialize_application()
    
    print(f"✓ Directories: {'OK' if result['directories'] else 'FAILED'}")
    print(f"✓ Database: {'OK' if result['database'] else 'FAILED'}")
    
    if result['admin_created']:
        print("✓ Default admin created")
    else:
        print("✓ Database already has users")


def check_status(args):
    """Check application and database status."""
    print("Checking Human Sort status...")
    health = check_database_health()
    
    print(f"Database accessible: {'YES' if health['database_accessible'] else 'NO'}")
    print(f"Tables exist: {'YES' if health['tables_exist'] else 'NO'}")
    print(f"User count: {health['user_count']}")
    
    if health['user_count'] == 0:
        print("\n⚠️  No users found. Run 'human-sort init' to create default admin.")


def create_admin(args):
    """Create a new admin user."""
    print("Creating new admin user...")
    admin, password = create_default_admin()
    
    if admin and password:
        print_admin_credentials(admin, password)
    else:
        print("Could not create admin user. Database may already have users.")
        print("Use the web interface to create additional admin users.")


def create_project(args):
    """Create a new project from JSONL file."""
    if not os.path.exists(args.file):
        print(f"Error: File '{args.file}' not found.")
        sys.exit(1)
    
    if not args.file.lower().endswith('.jsonl'):
        print("Error: File must have .jsonl extension.")
        sys.exit(1)
    
    try:
        with open(args.file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        print(f"Creating project '{args.name}' from '{args.file}'...")
        project, sample_count = create_project_from_jsonl(
            name=args.name,
            jsonl_content=content,
            description=args.description
        )
        
        print(f"✓ Project created successfully!")
        print(f"  Name: {project.name}")
        print(f"  Samples: {sample_count}")
        print(f"  ID: {project.id}")
        
        if args.assign_to:
            print(f"\nAssigning project to group '{args.assign_to}'...")
            categories = args.categories.split(',') if args.categories else None
            success = assign_project_to_group(
                project_name=args.name,
                group_name=args.assign_to,
                mode=args.mode or "ONCE_PER_USER",
                categories=categories
            )
            if success:
                print(f"✓ Project assigned to group '{args.assign_to}'")
                if categories:
                    print(f"  Categories: {', '.join(categories)}")
            else:
                print(f"⚠ Project already assigned to group '{args.assign_to}'")
        
    except Exception as e:
        print(f"Error creating project: {e}")
        sys.exit(1)


def list_all_projects(args):
    """List all projects."""
    projects = list_projects()
    
    if not projects:
        print("No projects found.")
        return
    
    print(f"\nFound {len(projects)} project(s):")
    print("-" * 80)
    print(f"{'Name':<20} {'Samples':<10} {'Labels':<10} {'Groups':<20} {'Description':<20}")
    print("-" * 80)
    
    for project in projects:
        groups = ", ".join([a["group_name"] for a in project["assignments"]])
        desc = project["description"] or ""
        if len(desc) > 18:
            desc = desc[:15] + "..."
        
        print(f"{project['name']:<20} {project['total_samples']:<10} {project['total_labels']:<10} {groups:<20} {desc:<20}")
    
    print("-" * 80)


def show_project(args):
    """Show detailed project information."""
    info = get_project_info(args.name)
    
    if not info:
        print(f"Project '{args.name}' not found.")
        sys.exit(1)
    
    print(f"\nProject: {info['name']}")
    print(f"ID: {info['id']}")
    print(f"Description: {info['description'] or 'None'}")
    print(f"Total Samples: {info['total_samples']}")
    print(f"Total Labels: {info['total_labels']}")
    
    if info['assignments']:
        print("\nGroup Assignments:")
        for assignment in info['assignments']:
            categories = ', '.join(assignment.get('categories', ['accept', 'reject']))
            print(f"  - {assignment['group_name']} ({assignment['mode']}) - Categories: {categories}")
    else:
        print("\nNo group assignments yet.")


def generate_users(args):
    """Generate users for labeling."""
    print(f"Generating {args.count} users for group '{args.group}'...")
    
    try:
        users = create_labeling_users(
            count=args.count,
            group_name=args.group,
            base_username=args.base_username
        )
        
        print_user_credentials(users)
        
        if args.save_to:
            with open(args.save_to, 'w') as f:
                f.write("# Human Sort Generated User Credentials\n")
                f.write("# DO NOT SHARE THIS FILE - CONTAINS PASSWORDS\n\n")
                for user in users:
                    f.write(f"Username: {user['username']}\n")
                    f.write(f"Email: {user['email']}\n")
                    f.write(f"Password: {user['password']}\n")
                    f.write(f"Group: {user['group']}\n")
                    f.write("-" * 40 + "\n")
            
            print(f"\nCredentials saved to: {args.save_to}")
            print("⚠️  IMPORTANT: Keep this file secure!")
        
    except Exception as e:
        print(f"Error generating users: {e}")
        sys.exit(1)


def assign_project(args):
    """Assign a project to a group."""
    try:
        categories = args.categories.split(',') if args.categories else None
        success = assign_project_to_group(
            project_name=args.project,
            group_name=args.group,
            mode=args.mode,
            categories=categories
        )
        
        if success:
            print(f"✓ Project '{args.project}' assigned to group '{args.group}' with mode '{args.mode}'")
            if categories:
                print(f"  Categories: {', '.join(categories)}")
        else:
            print(f"⚠ Project '{args.project}' already assigned to group '{args.group}'")
        
    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="human-sort",
        description="Human Sort - Human-in-the-loop data labeling"
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Start command (default)
    start_parser = subparsers.add_parser('start', help='Start the web server')
    start_parser.add_argument('--host', default='0.0.0.0', help='Host to bind to')
    start_parser.add_argument('--port', type=int, default=8000, help='Port to bind to')
    start_parser.add_argument('--reload', action='store_true', help='Enable auto-reload')
    start_parser.set_defaults(func=start_server)
    
    # Init command
    init_parser = subparsers.add_parser('init', help='Initialize database and create default admin')
    init_parser.set_defaults(func=init_db)
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Check application status')
    status_parser.set_defaults(func=check_status)
    
    # Admin command
    admin_parser = subparsers.add_parser('create-admin', help='Create admin user')
    admin_parser.set_defaults(func=create_admin)
    
    # Project commands
    project_parser = subparsers.add_parser('project', help='Project management commands')
    project_subparsers = project_parser.add_subparsers(dest='project_command', help='Project subcommands')
    
    # Create project
    create_project_parser = project_subparsers.add_parser('create', help='Create project from JSONL file')
    create_project_parser.add_argument('name', help='Project name')
    create_project_parser.add_argument('file', help='Path to JSONL file')
    create_project_parser.add_argument('--description', help='Project description')
    create_project_parser.add_argument('--assign-to', help='Assign to group immediately')
    create_project_parser.add_argument('--mode', choices=['ONCE_PER_USER', 'ONCE_PER_SAMPLE'], 
                                       default='ONCE_PER_USER', help='Assignment mode')
    create_project_parser.add_argument('--categories', help='Classification categories (comma-separated, defaults to "accept,reject")')
    create_project_parser.set_defaults(func=create_project)
    
    # List projects
    list_projects_parser = project_subparsers.add_parser('list', help='List all projects')
    list_projects_parser.set_defaults(func=list_all_projects)
    
    # Show project details
    show_project_parser = project_subparsers.add_parser('show', help='Show project details')
    show_project_parser.add_argument('name', help='Project name')
    show_project_parser.set_defaults(func=show_project)
    
    # Assign project to group
    assign_project_parser = project_subparsers.add_parser('assign', help='Assign project to group')
    assign_project_parser.add_argument('project', help='Project name')
    assign_project_parser.add_argument('group', help='Group name')
    assign_project_parser.add_argument('--mode', choices=['ONCE_PER_USER', 'ONCE_PER_SAMPLE'], 
                                       default='ONCE_PER_USER', help='Assignment mode')
    assign_project_parser.add_argument('--categories', help='Classification categories (comma-separated, defaults to "accept,reject")')
    assign_project_parser.set_defaults(func=assign_project)
    
    # User commands
    user_parser = subparsers.add_parser('users', help='User management commands')
    user_subparsers = user_parser.add_subparsers(dest='user_command', help='User subcommands')
    
    # Generate users
    generate_users_parser = user_subparsers.add_parser('generate', help='Generate users with auto credentials')
    generate_users_parser.add_argument('count', type=int, help='Number of users to create (1-100)')
    generate_users_parser.add_argument('--group', default='default', help='Group name (default: "default")')
    generate_users_parser.add_argument('--base-username', default='labeler', help='Base username (default: "labeler")')
    generate_users_parser.add_argument('--save-to', help='Save credentials to file')
    generate_users_parser.set_defaults(func=generate_users)
    
    args = parser.parse_args()
    
    # Handle nested subcommands
    if hasattr(args, 'project_command') and args.project_command:
        # Project subcommand
        if not hasattr(args, 'func'):
            project_parser.print_help()
            sys.exit(1)
    elif hasattr(args, 'user_command') and args.user_command:
        # User subcommand
        if not hasattr(args, 'func'):
            user_parser.print_help()
            sys.exit(1)
    elif not hasattr(args, 'func'):
        # Default to start command if no command specified
        args.func = start_server
        args.host = '0.0.0.0'
        args.port = 8000
        args.reload = False
    
    args.func(args)


if __name__ == "__main__":
    main()