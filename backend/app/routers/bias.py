"""Bias warnings endpoints."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..database import BiasWarning, SessionLocal
from ..dependencies import get_current_recruiter

router = APIRouter(prefix="/api/bias", tags=["bias"])

LIMITATIONS = (
    "TalentIQ's bias detection is rule-based (a curated lexicon plus consistency checks). "
    "It catches common biased wordings but it is NOT a guarantee of bias-free screening: "
    "language evolves, context matters, and a clean report does not prove absence of bias. "
    "Human review of every warning — and of screening outcomes — remains essential."
)


class StatusIn(BaseModel):
    status: str   # pending | reviewed | dismissed


@router.get("/limitations")
def limitations(recruiter: object = Depends(get_current_recruiter)):
    return {"text": LIMITATIONS}


@router.get("")
def list_warnings(job_id: int | None = None, source: str | None = None,
                  recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        q = db.query(BiasWarning).order_by(BiasWarning.created_at.desc())
        if job_id:
            q = q.filter(BiasWarning.job_id == job_id)
        if source:
            q = q.filter(BiasWarning.source == source)
        return [_w(w) for w in q.all()]
    finally:
        db.close()


@router.patch("/{warning_id}/status")
def set_status(warning_id: int, body: StatusIn, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        w = db.query(BiasWarning).get(warning_id)
        if not w:
            raise HTTPException(status_code=404, detail="Warning not found")
        if body.status not in ("pending", "reviewed", "dismissed"):
            raise HTTPException(status_code=422, detail="Invalid status")
        w.status = body.status
        db.commit()
        return _w(w)
    finally:
        db.close()


def _w(w: BiasWarning) -> dict:
    return {"id": w.id, "job_id": w.job_id, "matched_text": w.matched_text,
            "risk_category": w.risk_category, "explanation": w.explanation,
            "suggestion": w.suggestion, "status": w.status, "source": w.source,
            "created_at": w.created_at.isoformat() + "Z"}
