"""Auth dependency: require a valid recruiter token.

Two access paths are supported:
  - Authorization: Bearer <token> header (SPA fetch)
  - ?token=<token> query param (browser navigation to resume file downloads,
    which cannot set headers)
"""
from fastapi import Depends, Header, HTTPException, Query

from .database import Recruiter
from .services.auth import recruiter_for_token


def get_current_recruiter(
    authorization: str = Header(default=""),
    token: str = Query(default=""),
) -> Recruiter:
    value = authorization or ""
    if value.lower().startswith("bearer "):
        value = value[7:].strip()
    else:
        value = token
    rec = recruiter_for_token(value)
    if not rec:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return rec
