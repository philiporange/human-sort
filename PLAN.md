
# Architecture at a glance

* **Backend**: FastAPI (REST), Peewee ORM, SQLite (single-file DB), JWT auth (admin/user roles).
* **Frontend**: Simple mobile-first HTML/JS (Vanilla) served by FastAPI’s `StaticFiles`.
* **Storage**:

  * SQLite file (e.g. `./var/humansort.db`)
  * Uploaded JSONL datasets in `./var/uploads/`
  * Exported files in `./var/exports/`
* **Core concepts**:

  * **Users** (role: admin | user)
  * **Groups** (users belong to many groups)
  * **Datasets** (uploaded JSONL samples)
  * **Samples** (one row per JSON object)
  * **Assignments**: dataset is “assigned” to a group with a **mode**:

    * `ONCE_PER_USER` — each user in the group labels every sample at most once.
    * `ONCE_PER_SAMPLE` — each sample is labeled once by any one user in the group.
  * **Labels**: one per (user, sample) (or at most one, depending on mode)
  * **Progress**: computed from labels (per user, per group, per dataset)
* **Workflow**:

  1. Admin uploads JSONL → Dataset & Samples created.
  2. Admin assigns Dataset to Group with mode.
  3. A user in that group opens the labeling UI → fetches “next” sample according to the mode, swipes Left/Right (or chooses among N categories), submits label.
  4. Progress autosaves; users can pause/continue.
  5. Admin (and users with permission) export labeled data as JSONL.

---

# Data model (Peewee)

```python
# app/models.py
from datetime import datetime
from peewee import (
    SqliteDatabase, Model, AutoField, CharField, DateTimeField,
    BooleanField, ForeignKeyField, TextField, IntegerField, UniqueConstraint
)

db = SqliteDatabase('./var/humansort.db', pragmas={
    'journal_mode': 'wal',
    'cache_size': -1024 * 64,  # 64MB
    'foreign_keys': 1,
    'synchronous': 0
})

class BaseModel(Model):
    created_at = DateTimeField(default=datetime.utcnow)
    updated_at = DateTimeField(default=datetime.utcnow)

    def save(self, *args, **kwargs):
        self.updated_at = datetime.utcnow()
        return super().save(*args, **kwargs)

    class Meta:
        database = db

class User(BaseModel):
    id = AutoField()
    email = CharField(unique=True, index=True)
    password_hash = CharField()
    is_admin = BooleanField(default=False)
    display_name = CharField()

class Group(BaseModel):
    id = AutoField()
    name = CharField(unique=True)

class GroupMembership(BaseModel):
    id = AutoField()
    user = ForeignKeyField(User, backref='memberships', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='memberships', on_delete='CASCADE')

    class Meta:
        constraints = [UniqueConstraint('user', 'group')]

class Dataset(BaseModel):
    id = AutoField()
    name = CharField(unique=True)
    description = TextField(null=True)
    source_filename = CharField()
    total_samples = IntegerField(default=0)

class DatasetGroupAssignment(BaseModel):
    """
    mode: ONCE_PER_USER, ONCE_PER_SAMPLE
    """
    id = AutoField()
    dataset = ForeignKeyField(Dataset, backref='assignments', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='assignments', on_delete='CASCADE')
    mode = CharField()
    class Meta:
        constraints = [UniqueConstraint('dataset', 'group')]

class Sample(BaseModel):
    id = AutoField()
    dataset = ForeignKeyField(Dataset, backref='samples', on_delete='CASCADE', index=True)
    # original JSON object serialized as text (we’ll parse on demand)
    payload = TextField()

class Label(BaseModel):
    id = AutoField()
    sample = ForeignKeyField(Sample, backref='labels', on_delete='CASCADE', index=True)
    user = ForeignKeyField(User, backref='labels', on_delete='CASCADE', index=True)
    dataset = ForeignKeyField(Dataset, backref='labels', on_delete='CASCADE', index=True)
    group = ForeignKeyField(Group, backref='labels', on_delete='CASCADE', index=True)
    category = CharField()  # e.g., "left", "right", or any string
    metadata = TextField(null=True)  # optional per-label info
    class Meta:
        constraints = [UniqueConstraint('sample', 'user')]  # at most one label per user per sample

class Cursor(BaseModel):
    """
    Tracks a user's progress cursor per (dataset, group).
    This helps 'resume where you left off'. Not strictly necessary but improves UX.
    """
    id = AutoField()
    user = ForeignKeyField(User, backref='cursors', on_delete='CASCADE')
    dataset = ForeignKeyField(Dataset, backref='cursors', on_delete='CASCADE')
    group = ForeignKeyField(Group, backref='cursors', on_delete='CASCADE')
    # simple integer index among ordered sample ids
    last_index = IntegerField(default=-1)
    class Meta:
        constraints = [UniqueConstraint('user', 'dataset', 'group')]
```

**Notes**

* We enforce **(sample, user)** uniqueness for labels. For `ONCE_PER_SAMPLE` we prohibit further labels server-side by returning no “next” once a sample has any label.
* `Cursor` is optional optimization; “next sample” logic still checks DB constraints.

---

# Auth (JWT) & security

* **Password hashing**: `passlib[bcrypt]`
* **JWT**: `pyjwt`. Store user id and `is_admin`.

```python
# app/auth.py
import os, time, bcrypt, jwt
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from peewee import DoesNotExist
from .models import User

JWT_SECRET = os.getenv('JWT_SECRET', 'dev-not-secure')
JWT_ALG = 'HS256'
auth_scheme = HTTPBearer()

def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, h: str) -> bool:
    return bcrypt.checkpw(pw.encode(), h.encode())

def create_token(user: User) -> str:
    payload = {
        "sub": user.id,
        "email": user.email,
        "is_admin": user.is_admin,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60*60*24*30
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def get_current_user(token: HTTPAuthorizationCredentials = Depends(auth_scheme)) -> User:
    try:
        payload = jwt.decode(token.credentials, JWT_SECRET, algorithms=[JWT_ALG])
        user_id = payload["sub"]
        user = User.get_by_id(user_id)
        return user
    except (jwt.ExpiredSignatureError, jwt.DecodeError, KeyError, DoesNotExist):
        raise HTTPException(status_code=401, detail="Invalid or expired token.")

def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Admin only.")
    return user
```

---

# App bootstrapping & tables

```python
# app/db_init.py
import os, json
from .models import db, User, Group
from .auth import hash_password

def init_db():
    os.makedirs('./var/uploads', exist_ok=True)
    os.makedirs('./var/exports', exist_ok=True)
    with db:
        db.create_tables([
            User, Group,
            # import after due to circular reference in snippet:
        ])
```

(We'll create all tables in `main.py` once everything is defined—see below.)

---

# “Next sample” selection logic

* **ONCE\_PER\_USER**:

  * Next sample for a user in (dataset, group): smallest `Sample.id` that does **not** have a `Label` by this user.
* **ONCE\_PER\_SAMPLE**:

  * Next sample is the smallest `Sample.id` with **no** labels at all.

We also integrate **Cursor.last\_index** to bias iteration to resume from last viewed index and avoid race-y “first sample” repeats.

```python
# app/selector.py
from peewee import fn
from .models import Sample, Label, Cursor, DatasetGroupAssignment

def next_sample_for(user, dataset, group, mode):
    # Try to resume from cursor by id ordering.
    # Query IDs > last_index first, then wrap to start.
    last_idx = -1
    try:
        cur = Cursor.get(Cursor.user==user, Cursor.dataset==dataset, Cursor.group==group)
        last_idx = cur.last_index
    except Cursor.DoesNotExist:
        cur = None

    base = Sample.select().where(Sample.dataset==dataset).order_by(Sample.id)

    def pick(query):
        for s in query:
            if mode == "ONCE_PER_USER":
                exists = Label.select().where((Label.sample==s) & (Label.user==user)).exists()
                if not exists: 
                    return s
            elif mode == "ONCE_PER_SAMPLE":
                exists_any = Label.select().where(Label.sample==s).exists()
                if not exists_any:
                    return s
        return None

    q1 = base.where(Sample.id > last_idx)
    s = pick(q1)
    if s is None:
        s = pick(base)
    if s and cur:
        cur.last_index = s.id
        cur.save()
    elif s and not cur:
        Cursor.create(user=user, dataset=dataset, group=group, last_index=s.id)
    return s
```

---

# FastAPI app (key routes)

```python
# main.py
import os, json, io
from fastapi import FastAPI, UploadFile, File, Form, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from typing import Optional, List
from pydantic import BaseModel
from peewee import IntegrityError
from app.models import db, User, Group, GroupMembership, Dataset, Sample, Label, DatasetGroupAssignment, Cursor
from app.auth import hash_password, verify_password, create_token, get_current_user, require_admin
from app.selector import next_sample_for

app = FastAPI(title="Human Sort")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], allow_credentials=True
)

app.mount("/static", StaticFiles(directory="./static"), name="static")

# --- DB setup ---
with db:
    db.create_tables([User, Group, GroupMembership, Dataset, DatasetGroupAssignment, Sample, Label, Cursor])

# --- Schemas ---
class RegisterBody(BaseModel):
    email: str
    password: str
    display_name: str
    is_admin: bool = False

class LoginBody(BaseModel):
    email: str
    password: str

class CreateGroupBody(BaseModel):
    name: str

class AddUserToGroupBody(BaseModel):
    group_id: int
    user_id: int

class AssignDatasetBody(BaseModel):
    dataset_id: int
    group_id: int
    mode: str  # "ONCE_PER_USER" or "ONCE_PER_SAMPLE"

class SubmitLabelBody(BaseModel):
    sample_id: int
    dataset_id: int
    group_id: int
    category: str
    metadata: Optional[dict] = None

# --- Auth routes ---
@app.post("/auth/register")
def register(body: RegisterBody):
    try:
        u = User.create(
            email=body.email,
            password_hash=hash_password(body.password),
            display_name=body.display_name,
            is_admin=body.is_admin
        )
        return {"ok": True, "user_id": u.id}
    except IntegrityError:
        raise HTTPException(400, "Email already exists")

@app.post("/auth/login")
def login(body: LoginBody):
    try:
        u = User.get(User.email == body.email)
    except User.DoesNotExist:
        raise HTTPException(401, "Invalid email/password")
    if not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Invalid email/password")
    token = create_token(u)
    return {"ok": True, "token": token, "is_admin": u.is_admin, "display_name": u.display_name}

# --- Admin: groups & assignment ---
@app.post("/admin/groups", dependencies=[Depends(require_admin)])
def create_group(body: CreateGroupBody):
    g = Group.create(name=body.name)
    return {"ok": True, "group_id": g.id}

@app.post("/admin/groups/add-user", dependencies=[Depends(require_admin)])
def add_user(body: AddUserToGroupBody):
    try:
        GroupMembership.create(group=body.group_id, user=body.user_id)
    except IntegrityError:
        pass
    return {"ok": True}

@app.post("/admin/datasets/assign", dependencies=[Depends(require_admin)])
def assign_dataset(body: AssignDatasetBody):
    if body.mode not in ("ONCE_PER_USER", "ONCE_PER_SAMPLE"):
        raise HTTPException(400, "Invalid mode")
    try:
        DatasetGroupAssignment.create(dataset=body.dataset_id, group=body.group_id, mode=body.mode)
    except IntegrityError:
        raise HTTPException(400, "Dataset already assigned to this group")
    return {"ok": True}

# --- Admin: upload JSONL to create dataset ---
@app.post("/admin/datasets/upload", dependencies=[Depends(require_admin)])
async def upload_dataset(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    file: UploadFile = File(...)
):
    os.makedirs("./var/uploads", exist_ok=True)
    dst_path = f"./var/uploads/{name}.jsonl"
    content = await file.read()
    with open(dst_path, "wb") as f:
        f.write(content)

    ds = Dataset.create(name=name, description=description, source_filename=os.path.basename(dst_path))
    total = 0
    for line in content.splitlines():
        line = line.strip()
        if not line:
            continue
        # Validate JSON
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        Sample.create(dataset=ds, payload=json.dumps(obj))
        total += 1
    ds.total_samples = total
    ds.save()
    return {"ok": True, "dataset_id": ds.id, "total_samples": total}

# --- User: fetch next sample for a dataset in a group ---
@app.get("/label/next")
def next_sample(dataset_id: int, group_id: int, user: User = Depends(get_current_user)):
    # authorization: user must be in group & group has assignment
    try:
        GroupMembership.get(GroupMembership.user==user, GroupMembership.group==group_id)
    except GroupMembership.DoesNotExist:
        raise HTTPException(403, "Not in this group")

    try:
        assignment = DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == dataset_id) & 
            (DatasetGroupAssignment.group == group_id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    dataset = Dataset.get_by_id(dataset_id)
    sample = next_sample_for(user, dataset, assignment.group, assignment.mode)
    if not sample:
        return {"done": True}

    payload = json.loads(sample.payload)
    return {
        "done": False,
        "sample": {
            "id": sample.id,
            "payload": payload
        },
        "mode": assignment.mode
    }

# --- User: submit label ---
@app.post("/label/submit")
def submit_label(body: SubmitLabelBody, user: User = Depends(get_current_user)):
    # authorization
    try:
        GroupMembership.get(GroupMembership.user==user, GroupMembership.group==body.group_id)
    except GroupMembership.DoesNotExist:
        raise HTTPException(403, "Not in this group")
    # check assignment/mode
    try:
        assignment = DatasetGroupAssignment.get(
            (DatasetGroupAssignment.dataset == body.dataset_id) & 
            (DatasetGroupAssignment.group == body.group_id)
        )
    except DatasetGroupAssignment.DoesNotExist:
        raise HTTPException(404, "Dataset not assigned to this group")

    sample = Sample.get_by_id(body.sample_id)
    if sample.dataset_id != body.dataset_id:
        raise HTTPException(400, "Sample does not belong to dataset")

    # ONCE_PER_SAMPLE: prevent multiple labels for the same sample
    if assignment.mode == "ONCE_PER_SAMPLE":
        exists_any = Label.select().where(Label.sample==sample).exists()
        if exists_any:
            raise HTTPException(409, "Sample already labeled")

    try:
        Label.create(
            sample=sample, user=user, dataset=body.dataset_id, group=body.group_id,
            category=body.category, metadata=json.dumps(body.metadata) if body.metadata else None
        )
    except IntegrityError:
        # label already exists for this (user, sample)
        raise HTTPException(409, "You already labeled this sample")

    return {"ok": True}

# --- Progress endpoints ---
@app.get("/progress/user")
def user_progress(dataset_id: int, group_id: int, user: User = Depends(get_current_user)):
    total = Sample.select().where(Sample.dataset==dataset_id).count()
    my_labels = Label.select().where(
        (Label.dataset==dataset_id) & (Label.group==group_id) & (Label.user==user)
    ).count()
    return {"total": total, "labeled_by_me": my_labels}

@app.get("/progress/group", dependencies=[Depends(require_admin)])
def group_progress(dataset_id: int, group_id: int):
    total = Sample.select().where(Sample.dataset==dataset_id).count()
    # in ONCE_PER_SAMPLE, “labeled” is unique samples with any label
    labeled_samples = (Label
        .select(Label.sample)
        .where((Label.dataset==dataset_id) & (Label.group==group_id))
        .distinct().count())
    return {"total": total, "labeled_samples": labeled_samples}

# --- Export labeled data ---
@app.get("/admin/export/jsonl", dependencies=[Depends(require_admin)])
def export_jsonl(dataset_id: int, group_id: int, category_filter: Optional[str] = None):
    q = Label.select().where((Label.dataset==dataset_id) & (Label.group==group_id))
    if category_filter:
        q = q.where(Label.category == category_filter)

    out_path = f"./var/exports/dataset_{dataset_id}_group_{group_id}"
    if category_filter:
        out_path += f"_{category_filter}"
    out_path += ".jsonl"

    with open(out_path, "w", encoding="utf-8") as f:
        for lbl in q:
            obj = json.loads(lbl.sample.payload)
            row = {
                "sample_id": lbl.sample.id,
                "dataset_id": dataset_id,
                "group_id": group_id,
                "category": lbl.category,
                "payload": obj,
            }
            if lbl.metadata:
                row["metadata"] = json.loads(lbl.metadata)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    return {"ok": True, "path": out_path}
```

---

# Frontend (mobile-first, swipe-friendly)

Minimal single-page UI (served from `/static/index.html`). Features:

* Login
* Dataset/group selector (simple inputs for now)
* Render current sample nicely
* **Auto-detect images**: if a payload field looks like an image URL or `payload.images`/`payload.image_url`, render `<img>`
* Swipe left/right (touch) == left/right categories
* Keyboard shortcuts: ← / →, A / D
* Buttons for categories (fallback)

```html
<!-- static/index.html -->
<!doctype html>
<html>
<head>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>Human Sort</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 0; background: #fafafa; }
    header { padding: 12px; background: #111; color: #fff; }
    .container { padding: 12px; max-width: 720px; margin: 0 auto; }
    .card { background: #fff; border-radius: 12px; padding: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }
    .controls { display: flex; gap: 12px; justify-content: space-between; margin-top: 12px; }
    button { padding: 12px 16px; border-radius: 8px; border: none; font-size: 16px; }
    button.left { background: #f2dede; }
    button.right { background: #d9edf7; }
    pre { white-space: pre-wrap; word-wrap: break-word; }
    img { max-width: 100%; border-radius: 8px; margin: 8px 0; }
    .row { display: grid; gap: 8px; grid-template-columns: 1fr 1fr; }
    @media (max-width: 600px) { .row { grid-template-columns: 1fr; } }
    .pill { background:#eee; border-radius:999px; padding:6px 10px; font-size:12px; display:inline-block; margin-right:6px;}
  </style>
</head>
<body>
  <header><b>Human Sort</b></header>
  <div class="container">
    <div class="card" id="auth">
      <h3>Login</h3>
      <div class="row">
        <input id="email" placeholder="Email" />
        <input id="password" type="password" placeholder="Password" />
      </div>
      <button id="loginBtn">Login</button>
      <div id="whoami"></div>
    </div>

    <div class="card" style="margin-top:12px">
      <h3>Session</h3>
      <div class="row">
        <input id="datasetId" placeholder="Dataset ID" />
        <input id="groupId" placeholder="Group ID" />
      </div>
      <div>
        <span class="pill" id="modePill"></span>
        <span class="pill" id="progressPill"></span>
      </div>
      <button id="startBtn">Start / Next</button>
    </div>

    <div class="card" style="margin-top:12px" id="sampleCard">
      <h3>Sample</h3>
      <div id="render"></div>
      <div class="controls">
        <button class="left" id="leftBtn">← Left</button>
        <button class="right" id="rightBtn">Right →</button>
      </div>
      <small>Hotkeys: ← / A = Left, → / D = Right. Swipe horizontally on mobile.</small>
    </div>
  </div>

  <script>
    const state = {
      token: null,
      isAdmin: false,
      displayName: null,
      datasetId: null,
      groupId: null,
      currentSample: null,
      mode: null
    };

    function api(path, opts={}) {
      opts.headers = opts.headers || {};
      opts.headers['Content-Type'] = 'application/json';
      if (state.token) opts.headers['Authorization'] = 'Bearer ' + state.token;
      return fetch(path, opts).then(r => r.json());
    }

    document.getElementById('loginBtn').onclick = async () => {
      const email = document.getElementById('email').value;
      const password = document.getElementById('password').value;
      const res = await api('/auth/login', {method:'POST', body: JSON.stringify({email,password})});
      if (res.ok) {
        state.token = res.token; state.isAdmin = res.is_admin; state.displayName = res.display_name;
        document.getElementById('whoami').innerText = `Hello, ${state.displayName}${state.isAdmin?' (admin)':''}`;
      } else alert(res.detail || 'Login failed');
    };

    document.getElementById('startBtn').onclick = async () => {
      state.datasetId = parseInt(document.getElementById('datasetId').value);
      state.groupId = parseInt(document.getElementById('groupId').value);
      await nextSample();
    };

    async function nextSample() {
      const res = await api(`/label/next?dataset_id=${state.datasetId}&group_id=${state.groupId}`);
      if (res.done) {
        document.getElementById('modePill').innerText = '';
        document.getElementById('render').innerHTML = '<i>All done 🎉</i>';
        return;
      }
      state.currentSample = res.sample;
      state.mode = res.mode;
      document.getElementById('modePill').innerText = res.mode;
      renderSample(res.sample.payload);
      updateProgress();
    }

    async function updateProgress() {
      const res = await api(`/progress/user?dataset_id=${state.datasetId}&group_id=${state.groupId}`);
      if (res.total !== undefined) {
        document.getElementById('progressPill').innerText = `You: ${res.labeled_by_me}/${res.total}`;
      }
    }

    function looksLikeImageUrl(url) {
      if (typeof url !== 'string') return false;
      return url.match(/\.(png|jpe?g|gif|webp|bmp|svg)(\?.*)?$/i);
    }

    function renderSample(obj) {
      const el = document.getElementById('render');
      el.innerHTML = '';
      // Render known fields as images if present
      const candidates = [];
      if (obj.image_url) candidates.push(obj.image_url);
      if (obj.image) candidates.push(obj.image);
      if (Array.isArray(obj.images)) candidates.push(...obj.images);
      // Also scan shallow fields for URLs
      for (const [k,v] of Object.entries(obj)) {
        if (typeof v === 'string' && looksLikeImageUrl(v)) candidates.push(v);
      }
      const seen = new Set();
      for (const url of candidates) {
        if (typeof url === 'string' && looksLikeImageUrl(url) && !seen.has(url)) {
          const img = document.createElement('img'); img.src = url; el.appendChild(img); seen.add(url);
        }
      }
      const pre = document.createElement('pre');
      pre.textContent = JSON.stringify(obj, null, 2);
      el.appendChild(pre);
    }

    async function submit(category) {
      const body = {
        sample_id: state.currentSample.id,
        dataset_id: state.datasetId,
        group_id: state.groupId,
        category
      };
      const res = await api('/label/submit', {method: 'POST', body: JSON.stringify(body)});
      if (!res.ok) {
        alert(res.detail || 'Submit failed');
        return;
      }
      await nextSample();
    }

    document.getElementById('leftBtn').onclick = () => submit('left');
    document.getElementById('rightBtn').onclick = () => submit('right');

    // Keyboard
    window.addEventListener('keydown', (e) => {
      if (['ArrowLeft','a','A'].includes(e.key)) submit('left');
      if (['ArrowRight','d','D'].includes(e.key)) submit('right');
    });

    // Touch swipe
    let touchStartX = null;
    const card = document.getElementById('sampleCard');
    card.addEventListener('touchstart', (e) => {
      touchStartX = e.changedTouches[0].screenX;
    }, {passive:true});
    card.addEventListener('touchend', (e) => {
      if (touchStartX === null) return;
      const dx = e.changedTouches[0].screenX - touchStartX;
      if (dx < -50) submit('left');
      else if (dx > 50) submit('right');
      touchStartX = null;
    }, {passive:true});
  </script>
</body>
</html>
```

> You can extend the UI to support arbitrary category sets (not just left/right) by letting the assignment specify a **category schema** and rendering buttons dynamically. For now, we implement the two-category swipe case you asked for.

---

# Admin UX (quick endpoints)

* Create admin:

  * POST `/auth/register` with `is_admin=true`
* Create group:

  * POST `/admin/groups`
* Add user to group:

  * POST `/admin/groups/add-user`
* Upload dataset (JSONL):

  * POST `/admin/datasets/upload` (multipart)
* Assign dataset to group with mode:

  * POST `/admin/datasets/assign` with mode `ONCE_PER_USER` or `ONCE_PER_SAMPLE`
* Export:

  * GET `/admin/export/jsonl?dataset_id=...&group_id=...[&category_filter=...]`

---

# How assignment modes are enforced

* **ONCE\_PER\_USER**: users can each label a sample at most once (DB uniqueness on `(sample, user)`), but multiple users may label the same sample. The selector excludes samples already labeled by that user.
* **ONCE\_PER\_SAMPLE**: before accepting a label, server checks if any label already exists for that sample and returns 409 if so. The selector chooses only unlabeled samples.

---

# Concurrency notes

* SQLite + WAL mode is fine for modest concurrency. We minimize race conditions by:

  * Checking constraints **on submit** (server-side truth).
  * “Next” sample selection is idempotent; if two clients request the same sample at once under `ONCE_PER_SAMPLE`, only the first successful submit will pass; the second will receive 409 and then re-fetch next.
* For heavier loads, consider Postgres and row-level locking or an **assignment claim** table.

---

# Validation & image rendering

* The frontend checks for typical image URL extensions and common fields (`image_url`, `image`, `images`) and renders them.
* The raw JSON is always shown in a `<pre>` block for human interpretability.

---

# Progress calculation

* **Per user**: `/progress/user` counts labels by that user for (dataset, group) vs total samples.
* **Group** (admin): `/progress/group` counts distinct labeled samples vs total (useful for `ONCE_PER_SAMPLE`).

---

# Running locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install fastapi uvicorn peewee passlib[bcrypt] pyjwt python-multipart
mkdir -p var/uploads var/exports static app
# place the Python files as per snippets above
uvicorn main:app --reload
```

Open: `http://localhost:8000/static/index.html`

---

# Extensibility hooks (brief)

* **Category sets**: Add `AssignmentCategory` model and an endpoint to define categories per assignment; return them in `/label/next`; render dynamic buttons.
* **Once-per-user *and* consensus**: Permit multiple labels then compute consensus; add `min_votes` in `DatasetGroupAssignment`.
* **Arbitrary metadata**: UI can attach freeform QA notes to `metadata`.
* **Audit / Logs**: Add `EventLog` table for moderation.

---

# Minimal tests (outline)

* Create admin, user, group, membership.
* Upload dataset with 3 samples.
* Assign to group in `ONCE_PER_SAMPLE`; ensure only 3 labels total across all users.
* Re-assign in `ONCE_PER_USER`; ensure two users can each label all 3 (total 6 labels).
* Export and validate JSONL rows.

