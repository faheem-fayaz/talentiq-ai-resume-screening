"""Auth routes."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..dependencies import get_current_recruiter
from ..database import Recruiter
from ..services.auth import login as do_login

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(req: LoginRequest):
    result = do_login(req.email, req.password)
    if not result:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return result


@router.get("/me")
def me(recruiter: Recruiter = Depends(get_current_recruiter)):
    return {"id": recruiter.id, "email": recruiter.email, "name": recruiter.name}


@router.post("/logout")
def logout(recruiter: Recruiter = Depends(get_current_recruiter)):
    from ..services.auth import _tokens
    # tokens are single-instance; simplest logout: caller drops the token client-side
    return {"ok": True}
