"""Screening (ranking) endpoints."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..database import (AppSettings, Candidate, Job, ScreeningEvent, ScreeningResult,
                        SessionLocal)
from ..dependencies import get_current_recruiter
from ..services.scoring import DEFAULT_WEIGHTS, normalize_weights, screen_candidate

router = APIRouter(prefix="/api/screening", tags=["screening"])


class ScreenRequest(BaseModel):
    job_id: int
    candidate_ids: list[int] | None = None
    weights: dict | None = None


@router.post("/run")
def run_screening(req: ScreenRequest, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        job = db.query(Job).get(req.job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        settings = db.query(AppSettings).get(1)
        weights = req.weights or (settings.weights if settings else None) or DEFAULT_WEIGHTS
        weights = normalize_weights(weights)

        q = db.query(Candidate)
        if req.candidate_ids:
            q = q.filter(Candidate.id.in_(req.candidate_ids))
        else:
            q = q.filter((Candidate.job_id == req.job_id) | (Candidate.job_id.is_(None)))
        candidates = q.all()
        if not candidates:
            raise HTTPException(status_code=422, detail="No candidates to screen — upload resumes first.")

        # structural fairness: build the whitelisted feature dict ONLY from
        # skills/experience/education/projects/keyword text — never name/contact.
        results = []
        for c in candidates:
            feats = {
                "skills": c.skills or [],
                "education": c.education or [],
                "experience": c.experience or [],
                "projects": c.projects or [],
                "job_titles": c.job_titles or [],
                "total_years_experience": c.total_years_experience or 0,
                "text": c.raw_text or "",
            }
            r = screen_candidate(job, feats, weights)
            sr = ScreeningResult(
                candidate_id=c.id, job_id=job.id,
                overall_score=r["overall_score"],
                skills_score=r["skills_score"], experience_score=r["experience_score"],
                education_score=r["education_score"], projects_score=r["projects_score"],
                keywords_score=r["keywords_score"], skills_match_pct=r["skills_match_pct"],
                weights_used=r["weights_used"], matched_skills=r["matched_skills"],
                missing_skills=r["missing_skills"], strengths=r["strengths"],
                areas_for_review=r["areas_for_review"], needs_review=r["needs_review"],
                created_at=datetime.utcnow())
            db.add(sr)
            if c.screening_status == "new":
                c.screening_status = "screened"
            db.add(ScreeningEvent(candidate_id=c.id, actor="System", event_type="screened",
                                  detail=f"Screened against '{job.title}' — overall score {r['overall_score']}.",
                                  created_at=datetime.utcnow()))
            results.append({
                "candidate": {"id": c.id, "name": c.name,
                              "screening_status": c.screening_status},
                **{k: r[k] for k in ("overall_score", "skills_score", "experience_score",
                                     "education_score", "projects_score", "keywords_score",
                                     "skills_match_pct", "matched_skills", "missing_skills",
                                     "strengths", "areas_for_review", "needs_review",
                                     "experience_years", "education_found", "relevant_projects")},
            })
        db.commit()
        results.sort(key=lambda x: -x["overall_score"])
        return {"job": {"id": job.id, "title": job.title},
                "weights_used": weights,
                "notice": ("Scores are transparent, rule-based decision support for human review — "
                           "they are NOT automated hiring decisions. Protected characteristics "
                           "(name, gender, age, etc.) are structurally excluded from scoring."),
                "results": results}
    finally:
        db.close()


@router.get("/job/{job_id}")
def job_ranking(job_id: int, recruiter: object = Depends(get_current_recruiter)):
    """Latest stored ranking for a job, highest score first."""
    db = SessionLocal()
    try:
        job = db.query(Job).get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        rows = (db.query(ScreeningResult)
                .filter(ScreeningResult.job_id == job_id)
                .order_by(ScreeningResult.created_at.desc()).all())
        latest_by_candidate = {}
        for sr in rows:
            if sr.candidate_id not in latest_by_candidate:
                latest_by_candidate[sr.candidate_id] = sr
        out = []
        for cid, sr in latest_by_candidate.items():
            c = db.query(Candidate).get(cid)
            if not c:
                continue
            out.append({
                "candidate": {"id": c.id, "name": c.name,
                              "screening_status": c.screening_status,
                              "skills": (c.skills or [])[:12],
                              "total_years_experience": c.total_years_experience},
                **{k: getattr(sr, k) for k in
                   ("overall_score", "skills_score", "experience_score", "education_score",
                    "projects_score", "keywords_score", "skills_match_pct", "matched_skills",
                    "missing_skills", "strengths", "areas_for_review", "needs_review",
                    "weights_used")},
                "screened_at": sr.created_at.isoformat() + "Z",
            })
        out.sort(key=lambda x: -x["overall_score"])
        return {"job": {"id": job.id, "title": job.title}, "results": out}
    finally:
        db.close()


@router.get("/weights")
def get_weights(recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        settings = db.query(AppSettings).get(1)
        return {"weights": normalize_weights(settings.weights if settings else DEFAULT_WEIGHTS)}
    finally:
        db.close()
