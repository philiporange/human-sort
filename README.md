# Human Sort

**Human Sort** is a lightweight web app for human-in-the-loop data labeling.  
It lets you upload a dataset in **JSONL format**, then renders each JSON object in a human-friendly way for testers to categorize one by one – a bit like **Tinder for data**. The interface is **mobile-friendly** and supports **swipe left / right** interactions for binary categories.

---

## Features

- **Upload datasets (JSONL)**  
  Admins can upload JSONL files. Each line is stored as a separate sample.

- **Pretty sample display**  
  JSON objects are formatted nicely, and any fields containing image URLs are displayed as rendered images.

- **Labeling workflow**  
  - Swipe left/right on mobile (or click buttons / use arrow keys).  
  - Two modes for dataset–group assignments:  
    - **Once per user** – each user labels every sample once.  
    - **Once per sample** – each sample is labeled once by any user.

- **Accounts & Groups**  
  - Admin and user roles (JWT authentication).  
  - Users can be organized into groups.  
  - Datasets are assigned to groups with a chosen labeling mode.

- **Progress tracking**  
  - Users see their own progress (how many samples they’ve labeled).  
  - Admins can monitor group-level progress.

- **Export labeled data**  
  Admins can export labeled results back to JSONL, with sample payloads and chosen categories.

- **Mobile-first UI**  
  - Touch-friendly card layout.  
  - Swipe gestures, keyboard shortcuts, and fallback buttons.  
  - Automatically renders image fields.

---

## Tech Stack

- **Backend**: [FastAPI](https://fastapi.tiangolo.com/)  
- **Database**: [SQLite](https://sqlite.org/) via [Peewee ORM](http://docs.peewee-orm.com/)  
- **Auth**: JWT-based login (bcrypt password hashing)  
- **Frontend**: Vanilla HTML/JS served by FastAPI (no framework required)

---

## Getting Started

```bash
git clone https://github.com/yourname/human-sort.git
cd human-sort
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# start server
uvicorn main:app --reload
