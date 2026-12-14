# Human Sort

A lightweight web application for human-in-the-loop data labeling. Upload datasets in JSONL format, organize users into groups, and render each JSON object for labelers to categorize one by one. Includes a mobile-friendly interface with swipe gestures for binary classification.

## Features

- Upload JSONL datasets where each line is stored as a sample
- Pretty sample display with auto-rendered image URLs
- Two labeling modes: `ONCE_PER_USER` (each user labels every sample) and `ONCE_PER_SAMPLE` (each sample is labeled once by any user)
- Custom classification categories (defaults to `accept` and `reject`)
- User accounts with admin/user roles, HTTP-only session cookies, and group organization
- Per-user cursor tracking for resumable labeling and progress tracking for users and admins
- Export labeled or partially labeled data back to JSONL

## Installation

Requires Python 3.10 or higher.

```bash
pip install -e .
```

Or install dependencies directly:

```bash
pip install -r requirements.txt
```

## Quick Start

Start the server:

```bash
human-sort start
```

Or run as a Python module:

```bash
python -m human_sort
```

On first run, the database is initialized and default admin credentials (`admin@example.com` with a generated password) are printed to the console. Open `http://localhost:8000` in your browser.

### CLI Commands

```bash
human-sort start [--host HOST] [--port PORT] [--reload]
human-sort init           # Initialize database and default admin
human-sort status         # Check database status and user count
human-sort create-admin   # Create default admin user (when no users exist)

# User management
human-sort users generate 10 --group labelers --save-to credentials.txt

# Project management
human-sort project create NAME FILE.jsonl [--description DESC] [--assign-to GROUP] [--mode MODE] [--categories CATS]
human-sort project list
human-sort project show NAME
human-sort project assign PROJECT GROUP [--mode MODE] [--categories CATS]
```

## Configuration

Configuration is loaded from environment variables, a `.env` file (current or parent directory), `~/.human_sort/settings.yaml` (lowercase keys), and code defaults:

| Variable | Default | Description |
|----------|---------|-------------|
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `8000` | Server port |
| `DEBUG` | `false` | Debug mode |
| `DATA_DIR` | `~/.human_sort` | Data directory (env / `.env` only; stores `database.db`, `uploads/`, `exports/`) |
| `COOKIE_SECURE` | `false` | Set `Secure` attribute on session cookies |
| `LOG_LEVEL` | `INFO` | Logging level |

## Project Structure

- `human_sort/cli.py` - CLI entry point (`human-sort`)
- `human_sort/server.py` - FastAPI application and static web pages (`/`, `/login`, `/classify`, `/projects`, `/users`)
- `human_sort/api/` - REST API routers (`/auth`, `/label`, `/user`, `/progress`, `/admin`)
- `human_sort/models.py` - Peewee SQLite models (`User`, `Session`, `Group`, `GroupMembership`, `Dataset`, `DatasetGroupAssignment`, `Sample`, `Label`, `Cursor`)
- `human_sort/auth.py` - Password hashing (bcrypt) and session cookie authentication
- `human_sort/selector.py` - Cursor-based sample selection for `ONCE_PER_USER` and `ONCE_PER_SAMPLE` modes
- `human_sort/management.py` - Programmatic project and user management utilities
- `human_sort/database.py` - Database initialization, migrations, and health checks
- `human_sort/config.py` - Configuration loader and data paths
- `human_sort/static/` - Frontend HTML pages (`index.html`, `classify.html`, `projects.html`, `users.html`)

For full CLI, REST API, Python API, and troubleshooting details, see [USAGE.md](USAGE.md).
