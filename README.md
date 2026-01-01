# Human Sort

A lightweight web app for human-in-the-loop data labeling. Upload datasets in JSONL format, then render each JSON object for users to categorize one by one. Mobile-friendly with swipe gestures for binary classification.

## Features

- Upload JSONL datasets - each line is stored as a separate sample
- Pretty sample display with auto-rendered image URLs
- Two labeling modes: once per user or once per sample
- User accounts with admin/user roles and group organization
- Progress tracking for users and admins
- Export labeled data back to JSONL

## Installation

```bash
pip install -e .
```

Or install from requirements:

```bash
pip install -r requirements.txt
```

## Usage

Start the server:

```bash
human-sort start
```

Or run directly with Python:

```bash
python -m human_sort
```

On first run, default admin credentials are printed to the console. Open http://localhost:8000 in your browser.

### CLI Commands

```bash
human-sort init           # Initialize database
human-sort status         # Check application status
human-sort create-admin   # Create admin user

# Project management
human-sort project create NAME FILE.jsonl --assign-to GROUP
human-sort project list
human-sort project show NAME
human-sort project assign PROJECT GROUP

# User management
human-sort users generate 10 --group labelers --save-to credentials.txt
```

## Configuration

Configuration uses environment variables, `.env` files, or `~/.human_sort/settings.yaml`:

| Variable | Default | Description |
|----------|---------|-------------|
| HOST | 0.0.0.0 | Server bind address |
| PORT | 8000 | Server port |
| DEBUG | false | Debug mode |
| DATA_DIR | ~/.human_sort | Data storage directory |

## API

### Auth

- `POST /auth/login` - Login with email/password
- `POST /auth/logout` - Logout
- `GET /auth/me` - Get current user info

### Labeling

- `GET /label/next?dataset_id=N&group_id=N` - Get next sample
- `POST /label/submit` - Submit label

### Admin

- `GET /admin/projects` - List all projects
- `POST /admin/projects/create` - Create project from JSONL
- `POST /admin/users/generate` - Generate users
- `GET /admin/export/jsonl` - Export labeled data
