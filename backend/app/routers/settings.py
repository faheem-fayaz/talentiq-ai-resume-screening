"""Settings endpoints."""
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..database import AppSettings, SessionLocal
from ..dependencies import get_current_recruiter
from ..services.scoring import DEFAULT_WEIGHTS, normalize_weights

router = APIRouter(prefix="/api/settings", tags=["settings"])

DISCLOSURE = (
    "TalentIQ processes resumes with local, rule-based NLP (section detection, regex "
    "patterns, and a curated skill dictionary) — no external AI API is used. Screening "
    "scores are transparent weighted calculations of the five components shown with each "
    "result. Scores are decision support for human review, never automated hiring "
    "decisions. Protected characteristics (name, gender, age, religion, ethnicity, "
    "disability, photographs) are structurally excluded from scoring. Bias detection is "
    "lexicon-based; the system is not guaranteed bias-free."
)


class SettingsIn(BaseModel):
    weights: dict | None = None
    file_size_cap_mb: int | None = None


@router.get("")
def get_settings(recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        s = db.query(AppSettings).get(1)
        return {"weights": normalize_weights(s.weights if s else DEFAULT_WEIGHTS),
                "file_size_cap_mb": s.file_size_cap_mb if s else 10,
                "disclosure": DISCLOSURE}
    finally:
        db.close()


@router.put("")
def update_settings(body: SettingsIn, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        s = db.query(AppSettings).get(1)
        if body.weights is not None:
            s.weights = normalize_weights(body.weights)
        if body.file_size_cap_mb is not None:
            try:
                cap = int(body.file_size_cap_mb)
                if 1 <= cap <= 50:
                    s.file_size_cap_mb = cap
            except (TypeError, ValueError):
                pass
        s.updated_at = datetime.utcnow()
        db.commit()
        return {"weights": normalize_weights(s.weights),
                "file_size_cap_mb": s.file_size_cap_mb, "disclosure": DISCLOSURE}
    finally:
        db.close()
