# Human Sort - Usage Documentation

Human Sort is a lightweight web application for human-in-the-loop data labeling. Upload datasets in JSONL format, organize users into groups, and let them categorize samples through a mobile-friendly interface with swipe gestures.

## Quick Start

```bash
# Install
pip install -e .

# Start the server
human-sort start

# Open http://localhost:8000 in your browser
# Default admin credentials are printed to the console on first run
```

## Installation

### Prerequisites

- Python 3.10 or higher
- `pip`

### Install from source

```bash
git clone <repository-url>
cd human_sort
pip install -e .
```

### Install dependencies only

```bash
pip install -r requirements.txt
```

### Verify installation

```bash
human-sort status
```

Example output:
```
Checking Human Sort status...
Database accessible: YES
Tables exist: YES
User count: 1
```

## CLI Reference

### Starting the Server

```bash
# Default settings (0.0.0.0:8000)
human-sort start

# Custom host and port
human-sort start --host 127.0.0.1 --port 3000

# Development mode with auto-reload
human-sort start --reload

# Equivalent: run as a Python module (starts server on 0.0.0.0:8000)
python -m human_sort
```

Running `human-sort` with no subcommand also starts the server on `0.0.0.0:8000`.

### First-Time Setup

When the server starts (or when `human-sort init` is run) and no users exist in the database, a default admin account is created and printed to the console:

```
============================================================
HUMAN SORT - DEFAULT ADMIN CREATED
============================================================
Email:    admin@example.com
Password: <12-char generated password>
Groups:   default
============================================================
IMPORTANT: Save these credentials and change the password!
============================================================
```

### Database and Admin Commands

```bash
# Initialize directories, database tables, migrations, and default admin (if no users exist)
human-sort init

# Check database accessibility, tables, and user count
human-sort status

# Create default admin user (only succeeds if no users exist yet)
human-sort create-admin
```

### Generating Labeler Accounts

`human-sort users generate` creates between 1 and 100 non-admin users with random passwords and emails of the form `<base_username>_<6chars>@humansort.local`. If the target group does not exist yet, it is created automatically.

```bash
# Generate 5 users in the "labelers" group
human-sort users generate 5 --group labelers --base-username reviewer

# Generate 10 users and save credentials to a file
human-sort users generate 10 --group labelers --save-to credentials.txt
```

Flags:
- `count` (required, int): Number of users to create (`1`–`100`).
- `--group` (default: `default`): Group name.
- `--base-username` (default: `labeler`): Prefix for generated usernames.
- `--save-to`: Optional file path to write generated credentials.

### Managing Projects

Prepare a UTF-8 `.jsonl` file with one JSON object per line (`my_data.jsonl`):

```jsonl
{"text": "This is a great product!", "url": "https://example.com/image1.jpg"}
{"text": "Terrible experience", "url": "https://example.com/image2.jpg"}
{"text": "Average quality", "url": "https://example.com/image3.jpg"}
```

**Create a project:**

```bash
human-sort project create "Product Reviews" my_data.jsonl \
  --description "Customer review classification"
```

**Create and assign to an existing group:**

Note that `--assign-to` requires the group to already exist (for example, created via `human-sort users generate --group labelers` or `POST /admin/groups`).

```bash
human-sort project create "Product Reviews" my_data.jsonl \
  --assign-to labelers \
  --mode ONCE_PER_USER \
  --categories "positive,negative,neutral"
```

Flags for `project create`:
- `name` (required): Unique project name (max 100 characters).
- `file` (required): Path to a `.jsonl` file.
- `--description`: Optional project description.
- `--assign-to`: Optional existing group name to assign immediately.
- `--mode`: `ONCE_PER_USER` (default) or `ONCE_PER_SAMPLE`.
- `--categories`: Comma-separated category list (defaults to `accept,reject`).

**List all projects:**

```bash
human-sort project list
```

**Show project details:**

```bash
human-sort project show "Product Reviews"
```

**Assign an existing project to an existing group:**

```bash
human-sort project assign "Product Reviews" annotators \
  --mode ONCE_PER_SAMPLE \
  --categories "accept,reject"
```

Flags for `project assign`:
- `project` (required): Existing project name.
- `group` (required): Existing group name.
- `--mode`: `ONCE_PER_USER` (default) or `ONCE_PER_SAMPLE`.
- `--categories`: Comma-separated category list (defaults to `accept,reject`).

## Web UI Pages

The FastAPI server serves static HTML pages from `human_sort/static/`:

- `/` and `/login` (`index.html`) - Login and home page
- `/classify` (`classify.html`) - Sample labeling interface (supports buttons and swipe gestures)
- `/projects` (`projects.html`) - Project management interface
- `/users` (`users.html`) - User management interface

## REST API Reference

Authentication uses an HTTP-only session cookie named `session` (30-day expiration, `SameSite=Lax`).

### Authentication (`/auth`)

**`POST /auth/register`**

Register a new user account.

Request:
```json
{
  "email": "user@example.com",
  "password": "securepass123",
  "display_name": "John Doe",
  "is_admin": false
}
```
Validation: `password` min 8 characters; `display_name` 1–100 non-whitespace characters.

Response:
```json
{
  "ok": true,
  "user_id": 42
}
```

**`POST /auth/login`**

Authenticate and set the `session` cookie.

Request:
```json
{
  "email": "user@example.com",
  "password": "securepass123"
}
```

Response:
```json
{
  "ok": true,
  "is_admin": false,
  "display_name": "John Doe"
}
```

**`POST /auth/logout`** (Authenticated)

Delete the current session and clear the `session` cookie.

Response:
```json
{
  "ok": true
}
```

**`GET /auth/me`** (Authenticated)

Get the current authenticated user's profile.

Response:
```json
{
  "user_id": 42,
  "email": "user@example.com",
  "display_name": "John Doe",
  "is_admin": false
}
```

### Labeling (`/label`)

**`GET /label/next`** (Authenticated)

Get the next unlabeled sample for the current user in a dataset/group.

Query parameters:
- `dataset_id` (int)
- `group_id` (int)

Response (sample available):
```json
{
  "done": false,
  "sample": {
    "id": 123,
    "payload": {
      "text": "This is great!",
      "url": "https://example.com/image.jpg"
    }
  },
  "mode": "ONCE_PER_USER",
  "categories": ["accept", "reject"]
}
```

Response (all samples completed):
```json
{
  "done": true
}
```

**`POST /label/submit`** (Authenticated)

Submit a label for a sample.

Request:
```json
{
  "sample_id": 123,
  "dataset_id": 1,
  "group_id": 2,
  "category": "accept",
  "metadata": {
    "confidence": "high",
    "time_spent_ms": 2500
  }
}
```
`metadata` is optional. Returns `409` if the sample was already labeled by this user (or by any user in `ONCE_PER_SAMPLE` mode).

Response:
```json
{
  "ok": true
}
```

### User (`/user`)

**`GET /user/groups`** (Authenticated)

Get group names the current user belongs to.

Response:
```json
{
  "ok": true,
  "groups": ["labelers", "reviewers"]
}
```

**`GET /user/projects`** (Authenticated)

Get projects accessible to the current user through their group memberships.

Response:
```json
{
  "ok": true,
  "projects": [
    {
      "id": 1,
      "name": "Product Reviews",
      "description": "Customer review classification",
      "total_samples": 150,
      "assignments": [
        {
          "group_name": "labelers",
          "group_id": 2,
          "mode": "ONCE_PER_USER"
        }
      ]
    }
  ]
}
```

### Progress (`/progress`)

**`GET /progress/user`** (Authenticated)

Get the current user's labeling progress for a dataset and group.

Query parameters: `dataset_id` (int), `group_id` (int).

Response:
```json
{
  "total": 150,
  "labeled_by_me": 45
}
```

**`GET /progress/group`** (Admin only)

Get distinct labeled sample count for a group on a dataset.

Query parameters: `dataset_id` (int), `group_id` (int).

Response:
```json
{
  "total": 150,
  "labeled_samples": 120
}
```

### Admin (`/admin`)

All `/admin/*` endpoints require an authenticated admin user (`403` otherwise).

**`GET /admin/projects`**

List all projects with sample/label counts and group assignments.

**`GET /admin/projects/{project_name}`**

Get detailed information for a single project by name (`404` if not found).

Response:
```json
{
  "ok": true,
  "project": {
    "id": 1,
    "name": "Product Reviews",
    "description": "Customer reviews",
    "total_samples": 150,
    "total_labels": 45,
    "assignments": [
      {
        "group_id": 2,
        "group_name": "labelers",
        "mode": "ONCE_PER_USER",
        "categories": ["positive", "negative", "neutral"]
      }
    ]
  }
}
```

**`POST /admin/projects/create`**

Create a project from an uploaded `.jsonl` file (max 100 MB, UTF-8).

Request (`multipart/form-data`):
- `name` (string, 1–100 chars)
- `description` (string, optional, max 500 chars)
- `file` (`.jsonl` file upload)

Response:
```json
{
  "ok": true,
  "project_id": 1,
  "project_name": "Product Reviews",
  "total_samples": 150
}
```

**`POST /admin/projects/assign`**

Assign an existing project to an existing group by name.

Request:
```json
{
  "project_name": "Product Reviews",
  "group_name": "labelers",
  "mode": "ONCE_PER_USER",
  "categories": ["positive", "negative", "neutral"]
}
```
`categories` is optional (2–10 non-empty items; defaults to `["accept", "reject"]`).

Response:
```json
{
  "ok": true
}
```

**`PUT /admin/projects/assignments/update`**

Update the labeling mode and categories of an existing project/group assignment.

Request:
```json
{
  "project_name": "Product Reviews",
  "group_name": "labelers",
  "mode": "ONCE_PER_SAMPLE",
  "categories": ["accept", "reject"]
}
```

Response:
```json
{
  "ok": true,
  "message": "Assignment updated successfully"
}
```

**`POST /admin/users/generate`**

Generate 1–100 labeling users in a group (creates the group if it does not exist).

Request:
```json
{
  "count": 10,
  "group_name": "labelers",
  "base_username": "labeler"
}
```

Response:
```json
{
  "ok": true,
  "users_created": 10,
  "group_name": "labelers",
  "users": [
    {
      "id": 5,
      "username": "labeler_a3k9x2",
      "email": "labeler_a3k9x2@humansort.local",
      "password": "xP9$mK2#bL5%",
      "display_name": "Labeler a3k9x2",
      "group": "labelers"
    }
  ]
}
```

**`GET /admin/users`**

List all users and their group memberships.

**`POST /admin/groups`**

Create a new group.

Request: `{"name": "annotators"}`
Response: `{"ok": true, "group_id": 3}`

**`POST /admin/groups/add-user`**

Add a user to a group by ID (no-op if already a member).

Request:
```json
{
  "group_id": 3,
  "user_id": 5
}
```
Response: `{"ok": true}`

**`POST /admin/datasets/upload`**

Upload a `.jsonl` file (max 100 MB), save a copy to `UPLOADS_DIR`, and create a dataset.

Request (`multipart/form-data`):
- `name` (string, 1–100 chars)
- `description` (string, optional)
- `file` (`.jsonl` file upload)

Response:
```json
{
  "ok": true,
  "dataset_id": 1,
  "total_samples": 150
}
```

**`POST /admin/datasets/assign`**

Assign a dataset to a group by numeric IDs.

Request:
```json
{
  "dataset_id": 1,
  "group_id": 3,
  "mode": "ONCE_PER_USER",
  "categories": ["accept", "reject"]
}
```
Response: `{"ok": true}`

**`GET /admin/export/jsonl`**

Download labeled data as JSONL.

Query parameters:
- `dataset_id` (int)
- `group_name` (string)
- `category_filter` (string, optional)

Example output line:
```jsonl
{"sample_id": 1, "dataset_id": 1, "group_id": 2, "group_name": "labelers", "category": "positive", "payload": {"text": "Great!"}}
```
Includes `"metadata"` when present on the label.

**`GET /admin/export/partial-classification`**

Download all samples for a dataset/group, marking unlabeled samples as `"category": "unsorted"` and `"labeled": false` (when `include_unsorted=true`).

Query parameters:
- `dataset_id` (int)
- `group_name` (string)
- `include_unsorted` (bool, default: `true`)

**`GET /admin/export/summary`**

Download all labels for a dataset/group with `sample_id`, `category`, `payload`, and `metadata` (including `user_id` plus any submitted label metadata).

Query parameters: `dataset_id` (int), `group_name` (string).

**`GET /admin/export/category`**

Download only the original `payload` JSON objects for samples labeled with a specific category.

Query parameters: `dataset_id` (int), `group_name` (string), `category` (string).

## Python API

You can also call the management, database, and authentication modules directly from Python:

```python
from human_sort.database import initialize_application, check_database_health
from human_sort.management import (
    create_labeling_users,
    create_project_from_jsonl,
    assign_project_to_group,
    get_project_info,
    list_projects,
)

# Initialize database and directories
initialize_application()

# Generate users (also creates the group if needed)
users = create_labeling_users(count=3, group_name="labelers", base_username="reviewer")

# Create a project from JSONL text
with open("my_data.jsonl", "r", encoding="utf-8") as f:
    dataset, sample_count = create_project_from_jsonl(
        name="Product Reviews",
        jsonl_content=f.read(),
        description="Customer review classification",
    )

# Assign to group
assign_project_to_group(
    project_name="Product Reviews",
    group_name="labelers",
    mode="ONCE_PER_USER",
    categories=["positive", "negative", "neutral"],
)

# Inspect projects
print(get_project_info("Product Reviews"))
print(list_projects())
```

## Configuration

Configuration is resolved in priority order (highest to lowest):

1. Environment variables
2. `.env` file in the current directory or parent directory (`../.env`)
3. `~/.human_sort/settings.yaml` (lowercase keys)
4. Code defaults

### Configuration Variables

| Variable | `settings.yaml` key | Default | Description |
|----------|---------------------|---------|-------------|
| `HOST` | `host` | `0.0.0.0` | Default server bind address |
| `PORT` | `port` | `8000` | Default server port |
| `DEBUG` | `debug` | `false` | Enable debug mode (`true`/`1`/`yes`) |
| `COOKIE_SECURE` | `cookie_secure` | `false` | Require HTTPS for the `session` cookie |
| `LOG_LEVEL` | `log_level` | `INFO` | Logging level |
| `DATA_DIR` | *(env / `.env` only)* | `~/.human_sort` | Directory for `database.db`, `uploads/`, and `exports/` |

Session settings (`SESSION_COOKIE_NAME = "session"` and `SESSION_MAX_AGE_DAYS = 30`) are constants in `human_sort/config.py`.

Note: `human-sort start` accepts `--host` (default `0.0.0.0`) and `--port` (default `8000`) directly on the CLI, which override `HOST` and `PORT`.

### Example `.env`

```env
HOST=127.0.0.1
PORT=3000
DEBUG=true
COOKIE_SECURE=false
LOG_LEVEL=INFO
DATA_DIR=/var/lib/human_sort
```

### Example `~/.human_sort/settings.yaml`

Keys in `settings.yaml` must be lowercase:

```yaml
host: 127.0.0.1
port: 3000
debug: true
cookie_secure: false
log_level: INFO
```

### Data and Database Paths

By default, Human Sort stores files under `~/.human_sort/`:

- `~/.human_sort/database.db` - SQLite database (WAL mode)
- `~/.human_sort/uploads/` - Uploaded dataset files (from `/admin/datasets/upload`)
- `~/.human_sort/exports/` - Exports directory

To use a custom location:

```bash
export DATA_DIR=/custom/path
human-sort start
```

## Examples

### Example 1: Setting Up a Text Classification Task

Prepare `reviews.jsonl`:
```jsonl
{"id": 1, "text": "Best product ever! Highly recommend.", "source": "amazon"}
{"id": 2, "text": "Broke after one day. Waste of money.", "source": "amazon"}
{"id": 3, "text": "It's okay, nothing special.", "source": "ebay"}
```

Create the group/users, create the project, and start the server:
```bash
# Initialize database
human-sort init

# Generate 3 labelers (also creates the "labelers" group)
human-sort users generate 3 --group labelers --save-to team_credentials.txt

# Create project and assign to "labelers"
human-sort project create "Product Sentiment" reviews.jsonl \
  --description "Classify product reviews" \
  --assign-to labelers \
  --mode ONCE_PER_USER \
  --categories "positive,negative,neutral"

# Start server
human-sort start
```

Export results after labeling (after logging in as admin and saving cookies to `cookies.txt`):
```bash
# Login as admin and store session cookie
curl -c cookies.txt -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "admin_password_here"}'

# Export all labeled data
curl -b cookies.txt "http://localhost:8000/admin/export/jsonl?dataset_id=1&group_name=labelers" > results.jsonl

# Export only positive reviews (payloads only)
curl -b cookies.txt "http://localhost:8000/admin/export/category?dataset_id=1&group_name=labelers&category=positive" > positive.jsonl
```

### Example 2: Python HTTP Client Workflow

```python
import requests

BASE_URL = "http://localhost:8000"

session = requests.Session()
session.post(f"{BASE_URL}/auth/login", json={
    "email": "admin@example.com",
    "password": "admin_password_here",
}).raise_for_status()

# Upload and create project
with open("data.jsonl", "rb") as f:
    resp = session.post(
        f"{BASE_URL}/admin/projects/create",
        data={"name": "My Project", "description": "Automated project creation"},
        files={"file": ("data.jsonl", f, "application/jsonlines")},
    )
    resp.raise_for_status()
    project = resp.json()

# Generate workers (creates "workers" group)
resp = session.post(f"{BASE_URL}/admin/users/generate", json={
    "count": 5,
    "group_name": "workers",
    "base_username": "worker",
})
resp.raise_for_status()

# Assign project to group
session.post(f"{BASE_URL}/admin/projects/assign", json={
    "project_name": "My Project",
    "group_name": "workers",
    "mode": "ONCE_PER_SAMPLE",
    "categories": ["good", "bad"],
}).raise_for_status()

# Export labeled data
resp = session.get(f"{BASE_URL}/admin/export/jsonl", params={
    "dataset_id": project["project_id"],
    "group_name": "workers",
})
resp.raise_for_status()
with open("labeled_output.jsonl", "w", encoding="utf-8") as f:
    f.write(resp.text)
```

### Example 3: Resumable Labeling via API

```python
import requests

session = requests.Session()
session.post("http://localhost:8000/auth/login", json={
    "email": "labeler_a3k9x2@humansort.local",
    "password": "generated_password",
}).raise_for_status()

resp = session.get("http://localhost:8000/label/next", params={
    "dataset_id": 1,
    "group_id": 2,
})
sample = resp.json()

if not sample["done"]:
    session.post("http://localhost:8000/label/submit", json={
        "sample_id": sample["sample"]["id"],
        "dataset_id": 1,
        "group_id": 2,
        "category": "positive",
        "metadata": {"confidence": "high"},
    }).raise_for_status()
```

If passing a cookie manually instead of using `requests.Session()`, use the cookie name `session`:

```bash
curl -H "Cookie: session=<token>" "http://localhost:8000/auth/me"
```

### Example 4: Two-Pass Quality Control

```bash
# Create groups and users first
human-sort users generate 10 --group first_pass
human-sort users generate 2 --group reviewers

# First pass: each document labeled once by any worker
human-sort project create "Documents" docs.jsonl \
  --assign-to first_pass \
  --mode ONCE_PER_SAMPLE

# Second pass: each reviewer labels all documents
human-sort project assign "Documents" reviewers \
  --mode ONCE_PER_USER
```

## Troubleshooting

### Error: `Group '<name>' not found` when assigning a project

Create the group first, either by generating users for it (`human-sort users generate 1 --group <name>`) or via `POST /admin/groups`, then assign the project.

### Error: `Database file is locked`

Stop competing Human Sort processes using the same SQLite database and restart a single instance:

```bash
pkill -f human-sort
human-sort start
```

### Error: `Session expired` or `Not authenticated`

Sessions expire after 30 days (`SESSION_MAX_AGE_DAYS = 30`). Re-authenticate via `/auth/login` or the web login page. When using `curl` or custom clients, ensure the cookie is named `session`.

### Error: `Not in this group`

The authenticated user is not a member of the requested `group_id`. Add the user via `POST /admin/groups/add-user` or assign the project to one of the user's groups.

### Issue: Can't upload JSONL file

- File name must end with `.jsonl`.
- File must be valid UTF-8 and under 100 MB.
- Each non-empty line must be valid JSON (`project create` fails if more than 10 lines fail JSON parsing).

### Splitting large datasets

If splitting a large JSONL file into smaller batches, ensure each split file has a `.jsonl` extension:

```bash
split -l 1000 huge.jsonl batch_
for f in batch_*; do mv "$f" "$f.jsonl"; done
human-sort project create "Batch1" batch_aa.jsonl --assign-to workers
```

### Backing up or resetting the database

The SQLite database is stored at `~/.human_sort/database.db` (or `$DATA_DIR/database.db`):

```bash
# Backup
cp ~/.human_sort/database.db ~/backups/human_sort_$(date +%Y%m%d).db

# Delete a project directly via SQLite (CLI deletion is not implemented)
sqlite3 ~/.human_sort/database.db "DELETE FROM dataset WHERE name='Project Name';"
```

### Running behind HTTPS

Enable secure cookies and bind to localhost behind a TLS-terminating reverse proxy:

```bash
export COOKIE_SECURE=true
human-sort start --host 127.0.0.1 --port 8000
```

### Resetting a user's password

Password updates are not exposed in the CLI or API; update the hash directly in Python:

```python
from human_sort.auth import hash_password
from human_sort.models import User

admin = User.get(User.email == "admin@example.com")
admin.password_hash = hash_password("new_secure_password")
admin.save()
```
