"""Token-based recruiter authentication (local, SQLite-backed)."""
import secrets
from datetime import datetime

from ..database import Recruiter, SessionLocal

_tokens = {}  # token -> recruiter_id (in-memory; regenerated per boot, fine for a single-instance app)


def hash_password(password: str) -> str:
    import hashlib
    return hashlib.sha256(("talentiq::" + password).encode()).hexdigest()


def verify_password(password: str, password_hash: str) -> bool:
    return hash_password(password) == password_hash


def login(email: str, password: str):
    db = SessionLocal()
    try:
        rec = db.query(Recruiter).filter(Recruiter.email == (email or "").strip().lower()).first()
        if not rec or not verify_password(password or "", rec.password_hash):
            return None
        token = secrets.token_urlsafe(32)
        _tokens[token] = rec.id
        return {"token": token, "recruiter": {"id": rec.id, "email": rec.email, "name": rec.name}}
    finally:
        db.close()


def recruiter_for_token(token: str):
    if not token:
        return None
    rid = _tokens.get(token)
    if not rid:
        return None
    db = SessionLocal()
    try:
        return db.query(Recruiter).get(rid)
    finally:
        db.close()
