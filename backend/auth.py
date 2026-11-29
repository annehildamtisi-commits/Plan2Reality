"""Password hashing + signed tokens using only the standard library."""
import hashlib, hmac, secrets, base64, json, time, pathlib
from typing import Optional
from fastapi import Header, HTTPException, Query

_KEY = pathlib.Path(__file__).parent / ".secret"
if not _KEY.exists():
    _KEY.write_text(secrets.token_hex(32))
SECRET = _KEY.read_text().encode()

def hash_pw(pw: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(8)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 100_000).hex()}"

def check_pw(pw: str, stored: str) -> bool:
    return hmac.compare_digest(hash_pw(pw, stored.split("$")[0]), stored)

def make_token(uid: int) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"uid": uid, "exp": time.time() + 7 * 86400}).encode()).decode()
    return body + "." + hmac.new(SECRET, body.encode(), "sha256").hexdigest()

def current_user(authorization: Optional[str] = Header(None), t: Optional[str] = Query(None)) -> int:
    token = authorization.split(" ", 1)[1] if authorization and " " in authorization else t
    try:
        body, sig = (token or "").split(".")
        if not hmac.compare_digest(sig, hmac.new(SECRET, body.encode(), "sha256").hexdigest()):
            raise ValueError
        data = json.loads(base64.urlsafe_b64decode(body))
        if data["exp"] < time.time():
            raise ValueError
        return int(data["uid"])
    except Exception:
        raise HTTPException(401, "Please log in again")
