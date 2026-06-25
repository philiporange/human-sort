# Human Sort - Usage Documentation

Human Sort is a lightweight web application for human-in-the-loop data labeling. Upload datasets in JSONL format, organize users into groups, and let them categorize samples through a mobile-friendly interface with swipe gestures.

## Quick Start

```bash
# Install
pip install -e .

# Start the server
human-sort start

# Open http://localhost:8000 in your browser
# Default admin credentials will be printed to the console
```

## Installation

### Prerequisites

- Python 3.8 or higher
- pip package manager

### Install from source

```bash
git clone <repository-url>
cd human-sort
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

Expected output:
```
Checking Human Sort status...
Database accessible: YES
Tables exist: YES
User count: 1
```

## Basic Usage

### Starting the Server

**Default settings:**
```bash
human-sort start
```

Server starts at `http://0.0.0.0:8000`

**Custom host and port:**
```bash
human-sort start --host 127.0.0.1 --port 3000
```

**Development mode with auto-reload:**
```bash
human-sort start --reload
```

**Alternative: Run as Python module**
```bash
python -m human_sort
```

### First Time Setup

On first run, a default admin account is automatically created:

```
============================================================
HUMAN SORT - DEFAULT ADMIN CREATED
============================================================
Email:    admin@example.com
Password: aB3$xK9#mP2%
Groups:   default
============================================================
IMPORTANT: Save these credentials and change the password!
============================================================
```

### Creating a Project from JSONL

**Prepare your JSONL file** (`my_data.jsonl`):
```jsonl
{"text": "This is a great product!", "url": "https://example.com/image1.jpg"}
{"text": "Terrible experience", "url": "https://example.com/image2.jpg"}
{"text": "Average quality", "url": "https://example.com/image3.jpg"}
```

**Create the project:**
```bash
human-sort project create "Product Reviews" my_data.jsonl --description "Customer review classification"
```

Output:
```
Creating project 'Product Reviews' from 'my_data.jsonl'...
Project created successfully!
  Name: Product Reviews
  Samples: 3
  ID: 1
```

**Create and assign to a group simultaneously:**
```bash
human-sort project create "Product Reviews" my_data.jsonl \
  --assign-to labelers \
  --mode ONCE_PER_USER \
  --categories "positive,negative,neutral"
```

### Generating Labeler Accounts

**Generate 5 users for a labeling group:**
```bash
human-sort users generate 5 --group labelers --base-username reviewer
```

Output:
```
============================================================
🚀 GENERATED USER CREDENTIALS
============================================================
Username             Email                          Password        Group
--------------------------------------------------------------------------------
reviewer_a3k9x2      reviewer_a3k9x2@humansort.local  xP9$mK2#bL5%   labelers
reviewer_b7m4n8      reviewer_b7m4n8@humansort.local  nR3@vX8$tK1#   labelers
reviewer_c2p6q5      reviewer_c2p6q5@humansort.local  mB7!wJ4$rN9%   labelers
reviewer_d9k3v7      reviewer_d9k3v7@humansort.local  pL2#xM6$qT8@   labelers
reviewer_e4h8z1      reviewer_e4h8z1@humansort.local  kN5!bV9$wR3#   labelers
============================================================
⚠️  IMPORTANT: Save these credentials! They cannot be recovered.
============================================================
```

**Save credentials to a file:**
```bash
human-sort users generate 10 --group labelers --save-to credentials.txt
```

### Managing Projects

**List all projects:**
```bash
human-sort project list
```

Output:
```
Found 2 project(s):
--------------------------------------------------------------------------------
Name                 Samples    Labels     Groups               Description
--------------------------------------------------------------------------------
Product Reviews      150        45         labelers             Customer review...
Image Classification 1000       500        annotators           Product images
--------------------------------------------------------------------------------
```

**Show project details:**
```bash
human-sort project show "Product Reviews"
```

Output:
```
Project: Product Reviews
ID: 1
Description: Customer review classification
Total Samples: 150
Total Labels: 45

Group Assignments:
  - labelers (ONCE_PER_USER) - Categories: positive, negative, neutral
```

**Assign existing project to a group:**
```bash
human-sort project assign "Product Reviews" annotators \
  --mode ONCE_PER_SAMPLE \
  --categories "accept,reject"
```

### Database Management

**Initialize or reset database:**
```bash
human-sort init
```

**Check application status:**
```bash
human-sort status
```

**Create additional admin user:**
```bash
human-sort create-admin
```

## API Reference

### Authentication API

**POST /auth/register**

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

Response:
```json
{
  "ok": true,
  "user_id": 42
}
```

**POST /auth/login**

Authenticate and create session.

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

Session cookie is automatically set (HTTP-only, 30-day expiration).

**POST /auth/logout**

Logout and invalidate session.

Response:
```json
{
  "ok": true
}
```

**GET /auth/me**

Get current user information.

Response:
```json
{
  "user_id": 42,
  "email": "user@example.com",
  "display_name": "John Doe",
  "is_admin": false
}
```

### Labeling API

**GET /label/next**

Get the next sample to label.

Parameters:
- `dataset_id` (int): Dataset ID
- `group_id` (int): Group ID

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

Response (all done):
```json
{
  "done": true
}
```

**POST /label/submit**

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

Response:
```json
{
  "ok": true
}
```

### User API

**GET /user/groups**

Get groups the current user belongs to.

Response:
```json
{
  "ok": true,
  "groups": ["labelers", "reviewers"]
}
```

**GET /user/projects**

Get projects accessible to current user.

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

### Progress API

**GET /progress/user**

Get current user's labeling progress.

Parameters:
- `dataset_id` (int): Dataset ID
- `group_id` (int): Group ID

Response:
```json
{
  "total": 150,
  "labeled_by_me": 45
}
```

**GET /progress/group** (Admin only)

Get group's overall progress.

Parameters:
- `dataset_id` (int): Dataset ID
- `group_id` (int): Group ID

Response:
```json
{
  "total": 150,
  "labeled_samples": 120
}
```

### Admin API

**GET /admin/projects**

List all projects (admin only).

Response:
```json
{
  "ok": true,
  "projects": [
    {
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
  ]
}
```

**POST /admin/projects/create**

Create a new project from JSONL file (admin only).

Request (multipart/form-data):
- `name`: Project name (string)
- `description`: Project description (string, optional)
- `file`: JSONL file upload

Response:
```json
{
  "ok": true,
  "project_id": 1,
  "project_name": "Product Reviews",
  "total_samples": 150
}
```

**POST /admin/projects/assign**

Assign a project to a group (admin only).

Request:
```json
{
  "project_name": "Product Reviews",
  "group_name": "labelers",
  "mode": "ONCE_PER_USER",
  "categories": ["positive", "negative", "neutral"]
}
```

Response:
```json
{
  "ok": true
}
```

**PUT /admin/projects/assignments/update**

Update an existing assignment (admin only).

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

**POST /admin/users/generate**

Generate multiple labeling users (admin only).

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

**GET /admin/users**

List all users (admin only).

Response:
```json
{
  "ok": true,
  "users": [
    {
      "id": 1,
      "email": "admin@example.com",
      "display_name": "Default Admin",
      "is_admin": true,
      "groups": ["default"]
    }
  ]
}
```

**POST /admin/groups**

Create a new group (admin only).

Request:
```json
{
  "name": "annotators"
}
```

Response:
```json
{
  "ok": true,
  "group_id": 3
}
```

**GET /admin/export/jsonl**

Export labeled data as JSONL (admin only).

Parameters:
- `dataset_id` (int): Dataset ID
- `group_name` (string): Group name
- `category_filter` (string, optional): Filter by category

Response: JSONL file download

Example output:
```jsonl
{"sample_id": 1, "dataset_id": 1, "group_id": 2, "group_name": "labelers", "category": "positive", "payload": {"text": "Great!"}}
{"sample_id": 2, "dataset_id": 1, "group_id": 2, "group_name": "labelers", "category": "negative", "payload": {"text": "Bad"}}
```

**GET /admin/export/partial-classification**

Export including unlabeled samples (admin only).

Parameters:
- `dataset_id` (int): Dataset ID
- `group_name` (string): Group name
- `include_unsorted` (bool, default: true): Include unlabeled samples

Response: JSONL file with labeled and unlabeled samples

Example:
```jsonl
{"sample_id": 1, "category": "positive", "payload": {"text": "Great!"}, "labeled": true, "user_id": 5}
{"sample_id": 2, "category": "unsorted", "payload": {"text": "Unknown"}, "labeled": false}
```

**GET /admin/export/summary**

Export summary of all classifications (admin only).

Parameters:
- `dataset_id` (int): Dataset ID
- `group_name` (string): Group name

Response: JSONL file with all labels and metadata

**GET /admin/export/category**

Export samples of a specific category (admin only).

Parameters:
- `dataset_id` (int): Dataset ID
- `group_name` (string): Group name
- `category` (string): Category to export

Response: JSONL file containing only the payload objects

Example:
```jsonl
{"text": "This is great!", "url": "https://example.com/1.jpg"}
{"text": "Amazing product", "url": "https://example.com/5.jpg"}
```

## Configuration

Human Sort uses a hierarchical configuration system:

1. Environment variables (highest priority)
2. `.env` file in current directory
3. `~/.human_sort/settings.yaml`
4. Code defaults (lowest priority)

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `HOST` | `0.0.0.0` | Server bind address |
| `PORT` | `8000` | Server port |
| `DEBUG` | `false` | Enable debug mode |
| `DATA_DIR` | `~/.human_sort` | Data storage directory |
| `SESSION_MAX_AGE_DAYS` | `30` | Session expiration in days |
| `COOKIE_SECURE` | `false` | Require HTTPS for cookies |

### Using .env file

Create a `.env` file in your project directory:

```env
HOST=127.0.0.1
PORT=3000
DEBUG=true
DATA_DIR=/var/lib/human_sort
SESSION_MAX_AGE_DAYS=7
```

### Using settings.yaml

Create `~/.human_sort/settings.yaml`:

```yaml
HOST: 127.0.0.1
PORT: 3000
DEBUG: true
DATA_DIR: /var/lib/human_sort
SESSION_MAX_AGE_DAYS: 7
```

### Database Location

By default, the SQLite database is stored at:
```
~/.human_sort/human_sort.db
```

To change this, set the `DATA_DIR` environment variable:
```bash
export DATA_DIR=/custom/path
human-sort start
```

## Common Patterns

### Pattern 1: Binary Classification Workflow

**Setup:**
```bash
# Create project with accept/reject categories
human-sort project create "Image Quality" images.jsonl \
  --assign-to reviewers \
  --mode ONCE_PER_SAMPLE \
  --categories "accept,reject"

# Generate 5 reviewers
human-sort users generate 5 --group reviewers --save-to creds.txt
```

**Labeling on mobile:**
- Swipe right for "accept"
- Swipe left for "reject"
- Tap buttons for desktop

**Export results:**
```bash
curl "http://localhost:8000/admin/export/category?dataset_id=1&group_name=reviewers&category=accept" \
  -H "Cookie: session_id=..." > accepted.jsonl
```

### Pattern 2: Multi-Category Classification

**Setup:**
```bash
# Create project with custom categories
human-sort project create "Support Tickets" tickets.jsonl \
  --assign-to support \
  --mode ONCE_PER_USER \
  --categories "bug,feature,question,spam"
```

Each labeler will classify all samples once.

### Pattern 3: Multiple Annotators Per Sample

**Setup for agreement calculation:**
```bash
# Assign same project to multiple groups
human-sort project assign "Legal Docs" group_a --mode ONCE_PER_USER
human-sort project assign "Legal Docs" group_b --mode ONCE_PER_USER
human-sort project assign "Legal Docs" group_c --mode ONCE_PER_USER
```

Each group labels all samples independently. Calculate inter-annotator agreement from exports.

### Pattern 4: Progressive Labeling

**Start with small batch:**
```bash
# Initial 100 samples
human-sort project create "Batch1" batch1.jsonl --assign-to labelers
```

**Monitor progress via API:**
```python
import requests

response = requests.get(
    "http://localhost:8000/progress/group",
    params={"dataset_id": 1, "group_id": 1},
    cookies={"session_id": "..."}
)
print(f"Progress: {response.json()['labeled_samples']}/{response.json()['total']}")
```

**Add more samples when ready:**
```bash
human-sort project create "Batch2" batch2.jsonl --assign-to labelers
```

### Pattern 5: Custom Label Metadata

**Submit labels with timing information:**
```python
import requests
import time

start = time.time()
# User makes decision...
elapsed_ms = int((time.time() - start) * 1000)

requests.post(
    "http://localhost:8000/label/submit",
    json={
        "sample_id": 123,
        "dataset_id": 1,
        "group_id": 2,
        "category": "accept",
        "metadata": {
            "time_spent_ms": elapsed_ms,
            "confidence": "high",
            "notes": "Clear positive sentiment"
        }
    },
    cookies={"session_id": "..."}
)
```

Metadata is preserved in exports for analysis.

## Examples

### Example 1: Setting Up a Text Classification Task

**Prepare data** (`reviews.jsonl`):
```jsonl
{"id": 1, "text": "Best product ever! Highly recommend.", "source": "amazon"}
{"id": 2, "text": "Broke after one day. Waste of money.", "source": "amazon"}
{"id": 3, "text": "It's okay, nothing special.", "source": "ebay"}
```

**Create and deploy:**
```bash
# Start server
human-sort start &

# Initialize
human-sort init

# Create project
human-sort project create "Product Sentiment" reviews.jsonl \
  --description "Classify product reviews" \
  --assign-to labelers \
  --mode ONCE_PER_USER \
  --categories "positive,negative,neutral"

# Generate labelers
human-sort users generate 3 --group labelers --save-to team_credentials.txt

# Share credentials from team_credentials.txt with labelers
cat team_credentials.txt
```

**Labelers login and classify:**
1. Open `http://localhost:8000`
2. Login with provided credentials
3. Select "Product Sentiment" project
4. Classify samples using buttons or swipes

**Export results:**
```bash
# Get all labeled data
curl -b cookies.txt "http://localhost:8000/admin/export/jsonl?dataset_id=1&group_name=labelers" > results.jsonl

# Get only positive reviews
curl -b cookies.txt "http://localhost:8000/admin/export/category?dataset_id=1&group_name=labelers&category=positive" > positive.jsonl
```

### Example 2: Python Script Integration

**Automated labeling workflow:**

```python
import requests
import json

BASE_URL = "http://localhost:8000"

# Login as admin
session = requests.Session()
response = session.post(f"{BASE_URL}/auth/login", json={
    "email": "admin@example.com",
    "password": "admin_password_here"
})
print(f"Login: {response.json()}")

# Create project programmatically
with open("data.jsonl", "r") as f:
    files = {"file": ("data.jsonl", f, "application/jsonlines")}
    data = {
        "name": "My Project",
        "description": "Automated project creation"
    }
    response = session.post(f"{BASE_URL}/admin/projects/create", data=data, files=files)
    project = response.json()
    print(f"Created project: {project}")

# Generate users
response = session.post(f"{BASE_URL}/admin/users/generate", json={
    "count": 5,
    "group_name": "workers",
    "base_username": "worker"
})
users = response.json()["users"]
print(f"Generated {len(users)} users")

# Assign project
response = session.post(f"{BASE_URL}/admin/projects/assign", json={
    "project_name": "My Project",
    "group_name": "workers",
    "mode": "ONCE_PER_SAMPLE",
    "categories": ["good", "bad"]
})
print(f"Assignment: {response.json()}")

# Check progress later
response = session.get(f"{BASE_URL}/progress/group", params={
    "dataset_id": project["project_id"],
    "group_id": 1  # workers group ID
})
progress = response.json()
print(f"Progress: {progress['labeled_samples']}/{progress['total']}")

# Export when complete
response = session.get(f"{BASE_URL}/admin/export/jsonl", params={
    "dataset_id": project["project_id"],
    "group_name": "workers"
})
with open("labeled_output.jsonl", "w") as f:
    f.write(response.text)
```

### Example 3: Image Classification with URLs

**Prepare data** (`images.jsonl`):
```jsonl
{"url": "https://example.com/cat1.jpg", "filename": "cat1.jpg"}
{"url": "https://example.com/dog1.jpg", "filename": "dog1.jpg"}
{"url": "https://example.com/cat2.jpg", "filename": "cat2.jpg"}
```

**Setup:**
```bash
human-sort project create "Pet Classification" images.jsonl \
  --assign-to annotators \
  --mode ONCE_PER_USER \
  --categories "cat,dog,other"

human-sort users generate 2 --group annotators
```

The web interface automatically renders image URLs from the `url` field. Labelers will see the images and can swipe/click to classify.

### Example 4: Quality Control with Multiple Reviewers

**Setup:**
```bash
# First pass: quick classification
human-sort project create "Documents" docs.jsonl \
  --assign-to first_pass \
  --mode ONCE_PER_SAMPLE

human-sort users generate 10 --group first_pass

# Second pass: quality review
human-sort project assign "Documents" reviewers \
  --mode ONCE_PER_USER

human-sort users generate 2 --group reviewers
```

First pass: each document gets one label (fast).
Second pass: reviewers check all documents (quality control).

### Example 5: Resumable Progress

Users can stop and resume labeling:

```python
import requests

session = requests.Session()
session.post("http://localhost:8000/auth/login", json={
    "email": "labeler_a3k9x2@humansort.local",
    "password": "xP9$mK2#bL5%"
})

# Get next sample (resumes from where user left off)
response = session.get("http://localhost:8000/label/next", params={
    "dataset_id": 1,
    "group_id": 2
})

sample = response.json()
if not sample["done"]:
    print(f"Sample {sample['sample']['id']}: {sample['sample']['payload']}")

    # Submit label
    session.post("http://localhost:8000/label/submit", json={
        "sample_id": sample["sample"]["id"],
        "dataset_id": 1,
        "group_id": 2,
        "category": "positive"
    })
```

The cursor system tracks progress per user, so they always resume where they stopped.

## Troubleshooting

### Error: "Database file is locked"

**Cause:** Multiple processes accessing the database simultaneously.

**Solution:** Stop all Human Sort instances and restart:
```bash
pkill -f human-sort
human-sort start
```

### Error: "Email already exists"

**Cause:** Attempting to create a user with duplicate email.

**Solution:** Use the existing user or choose a different email:
```bash
human-sort users generate 5 --base-username worker2
```

### Error: "Session expired"

**Cause:** Session cookie expired (default: 30 days).

**Solution:** Login again through the web interface or API.

To extend session duration:
```bash
export SESSION_MAX_AGE_DAYS=90
human-sort start
```

### Error: "Not in this group"

**Cause:** User trying to access a project not assigned to their group.

**Solution:** Add user to the correct group via admin panel or assign project to user's group:
```bash
human-sort project assign "My Project" user_group_name
```

### Issue: No samples appearing for labeling

**Check 1:** Verify project has samples:
```bash
human-sort project show "My Project"
```

**Check 2:** Verify assignment exists:
```bash
human-sort project list
```

**Check 3:** Verify user is in correct group:
```bash
# Via API as admin
curl http://localhost:8000/admin/users -b cookies.txt
```

### Issue: Can't upload JSONL file

**Check 1:** Verify file is valid JSONL (one JSON object per line):
```bash
# Test with jq
cat myfile.jsonl | while read line; do echo "$line" | jq .; done
```

**Check 2:** Check file size (max 100MB):
```bash
ls -lh myfile.jsonl
```

**Check 3:** Verify UTF-8 encoding:
```bash
file myfile.jsonl
# Should output: UTF-8 Unicode text
```

### Issue: Performance slow with large datasets

**Solution 1:** Enable database optimizations (already default):
```python
# Database uses WAL mode with optimized cache
# Configuration in human_sort/models.py
```

**Solution 2:** Limit samples per project:
```bash
# Split large files
split -l 1000 huge.jsonl batch_
# Create separate projects
human-sort project create "Batch1" batch_aa --assign-to workers
human-sort project create "Batch2" batch_ab --assign-to workers
```

### FAQ

**Q: Can I change categories after creating a project?**

A: Yes, use the update assignment endpoint:
```bash
curl -X PUT http://localhost:8000/admin/projects/assignments/update \
  -H "Content-Type: application/json" \
  -b cookies.txt \
  -d '{
    "project_name": "My Project",
    "group_name": "labelers",
    "mode": "ONCE_PER_USER",
    "categories": ["new", "updated", "categories"]
  }'
```

**Q: What's the difference between ONCE_PER_USER and ONCE_PER_SAMPLE?**

A:
- `ONCE_PER_USER`: Each user labels all samples once (use for multiple annotators per sample)
- `ONCE_PER_SAMPLE`: Each sample is labeled once by any user (use for single annotation per sample)

**Q: Can I delete or reset a project?**

A: Currently, deletion is not implemented in CLI. Use SQL directly:
```bash
sqlite3 ~/.human_sort/human_sort.db "DELETE FROM dataset WHERE name='Project Name';"
```

**Q: How do I backup my data?**

A: Copy the database file:
```bash
cp ~/.human_sort/human_sort.db ~/backups/human_sort_$(date +%Y%m%d).db
```

**Q: Can I use Human Sort over the internet?**

A: Yes, but enable HTTPS and secure cookies:
```bash
export COOKIE_SECURE=true
# Use a reverse proxy like nginx with SSL
human-sort start --host 127.0.0.1
```

**Q: How do I change admin password?**

A: Currently requires direct database access:
```python
from human_sort.auth import hash_password
from human_sort.models import User

admin = User.get(User.email == "admin@example.com")
admin.password_hash = hash_password("new_secure_password")
admin.save()
```

**Q: Can I customize the web interface?**

A: Yes, edit HTML files in `human_sort/static/`:
- `index.html` - Login and home page
- `classify.html` - Labeling interface
- `projects.html` - Project management
- `users.html` - User management

**Q: How do I integrate with external tools?**

A: Use the REST API with any HTTP client. All data is in JSON/JSONL format for easy integration with data pipelines, analysis tools, or ML frameworks.