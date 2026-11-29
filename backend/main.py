"""Plan2Reality AI - FastAPI backend.
Run from project root:  uvicorn backend.main:app --reload --port 8000
"""
import sys, json, uuid, pathlib, sqlite3
sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent))
from typing import Optional
from fastapi import FastAPI, File, Form, UploadFile, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from ai.parser import parse
from ai.assistant import ask
from ai.make_samples import sample, NAMES
from backend import db
from backend.auth import hash_pw, check_pw, make_token, current_user

ROOT = pathlib.Path(__file__).resolve().parent
UP = ROOT / "uploads"; UP.mkdir(exist_ok=True)
app = FastAPI(title="Plan2Reality AI", version="2.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

@app.on_event("startup")
def _start():
    db.init()

# ---------- auth ----------
class Register(BaseModel):
    name: str; email: str; password: str
class Login(BaseModel):
    email: str; password: str

def _user(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"]}

@app.post("/api/auth/register")
def register(b: Register):
    if len(b.password) < 6 or "@" not in b.email or not b.name.strip():
        raise HTTPException(400, "Enter a name, a valid email and a password of 6+ characters")
    try:
        with db.conn() as c:
            uid = c.execute("INSERT INTO users(name,email,pw) VALUES(?,?,?)", (b.name.strip(), b.email.lower().strip(), hash_pw(b.password))).lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(409, "That email is already registered")
    return {"token": make_token(uid), "user": {"id": uid, "name": b.name.strip(), "email": b.email.lower().strip()}}

@app.post("/api/auth/login")
def login(b: Login):
    with db.conn() as c:
        row = c.execute("SELECT * FROM users WHERE email=?", (b.email.lower().strip(),)).fetchone()
    if not row or not check_pw(b.password, row["pw"]):
        raise HTTPException(401, "Wrong email or password")
    return {"token": make_token(row["id"]), "user": _user(row)}

@app.get("/api/auth/me")
def me(uid: int = Depends(current_user)):
    with db.conn() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not row:
        raise HTTPException(401, "Unknown user")
    return _user(row)

# ---------- analysis ----------
def _store(uid: int, name: str, data: bytes, plan: dict) -> dict:
    fn = f"{uuid.uuid4().hex}.png"; (UP / fn).write_bytes(data)
    with db.conn() as c:
        pid = c.execute("INSERT INTO projects(user_id,name,plan,image) VALUES(?,?,?,?)", (uid, name, json.dumps(plan), fn)).lastrowid
    return {"id": pid, "name": name, "plan": plan}

@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...), width_m: Optional[float] = Form(None), uid: int = Depends(current_user)):
    data = await file.read()
    if len(data) > 10_000_000:
        raise HTTPException(413, "Image too large (max 10 MB)")
    try:
        plan = parse(data, width_m=width_m or None)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not plan["rooms"]:
        raise HTTPException(422, "No enclosed rooms were found. Use a clear plan with closed, dark walls on a light background.")
    return _store(uid, pathlib.Path(file.filename or "Floor plan").stem[:40], data, plan)

@app.get("/api/samples")
def samples():
    return NAMES

@app.post("/api/sample/{name}")
def make_sample(name: str, uid: int = Depends(current_user)):
    if name not in NAMES:
        raise HTTPException(404, "Unknown sample")
    data = sample(name)
    return _store(uid, NAMES[name], data, parse(data))

# ---------- projects ----------
def _own(pid: int, uid: int):
    with db.conn() as c:
        row = c.execute("SELECT * FROM projects WHERE id=? AND user_id=?", (pid, uid)).fetchone()
    if not row:
        raise HTTPException(404, "Project not found")
    return row

@app.get("/api/projects")
def projects(uid: int = Depends(current_user)):
    with db.conn() as c:
        rows = c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY id DESC", (uid,)).fetchall()
    out = []
    for r in rows:
        p = json.loads(r["plan"])
        out.append({"id": r["id"], "name": r["name"], "created": r["created"], "rooms": len(p["rooms"]), "doors": len(p["doors"]),
                    "windows": len(p.get("windows", [])), "area": round(sum(x["area"] for x in p["rooms"]), 1)})
    return out

@app.get("/api/projects/{pid}")
def project(pid: int, uid: int = Depends(current_user)):
    r = _own(pid, uid)
    return {"id": r["id"], "name": r["name"], "plan": json.loads(r["plan"])}

class Edit(BaseModel):
    plan: dict
@app.put("/api/projects/{pid}")
def edit(pid: int, b: Edit, uid: int = Depends(current_user)):
    _own(pid, uid)
    with db.conn() as c:
        c.execute("UPDATE projects SET plan=? WHERE id=?", (json.dumps(b.plan), pid))
    return {"ok": True}

@app.delete("/api/projects/{pid}")
def delete(pid: int, uid: int = Depends(current_user)):
    r = _own(pid, uid)
    (UP / r["image"]).unlink(missing_ok=True)
    with db.conn() as c:
        c.execute("DELETE FROM projects WHERE id=?", (pid,))
    return {"ok": True}

@app.get("/api/projects/{pid}/image")
def image(pid: int, uid: int = Depends(current_user)):
    return FileResponse(UP / _own(pid, uid)["image"], media_type="image/png")

# ---------- spatial assistant ----------
class Q(BaseModel):
    question: str; plan: dict
@app.post("/api/ask")
def ask_q(q: Q, uid: int = Depends(current_user)):
    return ask(q.plan, q.question)

# serve the built frontend (after `npm run build`) so the whole app runs from one port
DIST = ROOT.parent / "frontend" / "dist"
if DIST.exists():
    app.mount("/", StaticFiles(directory=DIST, html=True), name="web")
