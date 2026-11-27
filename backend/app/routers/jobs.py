"""Job CRUD + requirement extraction."""
import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..database import AppSettings, Job, SessionLocal, get_db
from ..dependencies import get_current_recruiter
from ..services.bias import analyze_job_description
from ..services.job_extract import extract_requirements

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class JobIn(BaseModel):
    title: str
    department: str = ""
    description: str = ""
    required_skills: list[str] = []
    preferred_skills: list[str] = []
    min_years_experience: int = 0
    required_education: str = ""
    keywords: list[str] = []
    status: str = "open"


class ExtractIn(BaseModel):
    description: str


@router.post("/extract-requirements")
def extract(desc: ExtractIn, recruiter: object = Depends(get_current_recruiter)):
    return extract_requirements(desc.description)


@router.get("")
def list_jobs(recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        jobs = db.query(Job).order_by(Job.created_at.desc()).all()
        from ..database import Candidate
        return [{**_job_dict(j),
                 "candidate_count": db.query(Candidate).filter(Candidate.job_id == j.id).count()}
                for j in jobs]
    finally:
        db.close()


@router.post("")
def create_job(job_in: JobIn, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        if not (job_in.title or "").strip():
            raise HTTPException(status_code=422, detail="Job title is required")
        now = datetime.utcnow()
        job = Job(title=job_in.title.strip(), department=job_in.department.strip(),
                  description=job_in.description, required_skills=job_in.required_skills,
                  preferred_skills=job_in.preferred_skills,
                  min_years_experience=job_in.min_years_experience,
                  required_education=job_in.required_education,
                  keywords=job_in.keywords, status=job_in.status,
                  created_at=now, updated_at=now)
        db.add(job)
        db.commit()
        return _job_dict(job)
    finally:
        db.close()


@router.get("/{job_id}")
def get_job(job_id: int, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        job = db.query(Job).get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        return _job_dict(job)
    finally:
        db.close()


@router.put("/{job_id}")
def update_job(job_id: int, job_in: JobIn, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        job = db.query(Job).get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        for field, value in [("title", job_in.title), ("department", job_in.department),
                             ("description", job_in.description),
                             ("required_skills", job_in.required_skills),
                             ("preferred_skills", job_in.preferred_skills),
                             ("min_years_experience", job_in.min_years_experience),
                             ("required_education", job_in.required_education),
                             ("keywords", job_in.keywords), ("status", job_in.status)]:
            setattr(job, field, value)
        job.updated_at = datetime.utcnow()
        db.commit()
        return _job_dict(job)
    finally:
        db.close()


@router.delete("/{job_id}")
def delete_job(job_id: int, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        job = db.query(Job).get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        db.query(Job).filter(Job.id == job_id).delete()
        db.commit()
        return {"ok": True}
    finally:
        db.close()


@router.post("/{job_id}/bias-analysis")
def run_bias_analysis(job_id: int, recruiter: object = Depends(get_current_recruiter)):
    from ..database import BiasWarning
    db = SessionLocal()
    try:
        job = db.query(Job).get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        # replace pending job_description warnings; keep recruiter-status ones
        db.query(BiasWarning).filter(
            BiasWarning.job_id == job_id,
            BiasWarning.source == "job_description",
            BiasWarning.status == "pending").delete()
        db.commit()
        created = []
        for w in analyze_job_description(job):
            bw = BiasWarning(job_id=job_id, **w, status="pending", created_at=datetime.utcnow())
            db.add(bw)
            created.append(bw)
        job.bias_analyzed_at = datetime.utcnow()
        db.commit()
        return {"created": len(created),
                "warnings": [_warning_dict(w) for w in created]}
    finally:
        db.close()


def _job_dict(j: Job) -> dict:
    return {
        "id": j.id, "title": j.title, "department": j.department,
        "description": j.description, "required_skills": j.required_skills or [],
        "preferred_skills": j.preferred_skills or [],
        "min_years_experience": j.min_years_experience,
        "required_education": j.required_education, "keywords": j.keywords or [],
        "status": j.status, "bias_analyzed_at": j.bias_analyzed_at.isoformat() + "Z" if j.bias_analyzed_at else None,
        "created_at": j.created_at.isoformat() + "Z",
    }


def _warning_dict(w) -> dict:
    return {"id": w.id, "job_id": w.job_id, "matched_text": w.matched_text,
            "risk_category": w.risk_category, "explanation": w.explanation,
            "suggestion": w.suggestion, "status": w.status, "source": w.source,
            "created_at": w.created_at.isoformat() + "Z"}
