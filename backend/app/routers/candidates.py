"""Candidate upload (resume parsing), listing, detail, notes, decisions, resume files."""
import os
import shutil
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from ..database import (Candidate, Job, RecruiterNote, ScreeningEvent, SessionLocal,
                        UPLOAD_DIR, get_db)
from ..dependencies import get_current_recruiter
from ..services.bias import candidate_consistency_flags
from ..services.extract import extract_text
from ..services.parser import parse_resume

router = APIRouter(prefix="/api/candidates", tags=["candidates"])

ALLOWED_EXT = {".pdf", ".docx"}


class NoteIn(BaseModel):
    body: str


class DecisionIn(BaseModel):
    decision: str          # shortlisted | rejected | new
    reason: str = ""


def _actor(recruiter) -> str:
    return getattr(recruiter, "name", None) or "Recruiter"


def _log_event(db, candidate_id, event_type, detail, actor):
    db.add(ScreeningEvent(candidate_id=candidate_id, actor=actor, event_type=event_type,
                          detail=detail, created_at=datetime.utcnow()))


@router.post("/upload")
async def upload_resumes(
    files: list[UploadFile] = File(...),
    job_id: int | None = None,
    recruiter: object = Depends(get_current_recruiter),
    size_cap_mb: int = 10,
):
    db = SessionLocal()
    results = []
    try:
        settings_cap = size_cap_mb * 1024 * 1024
        job = db.query(Job).get(job_id) if job_id else None
        for f in files:
            ext = Path(f.filename or "").suffix.lower()
            data = await f.read()
            try:
                if ext not in ALLOWED_EXT:
                    raise ValueError(f"Unsupported file type '{ext or 'unknown'}' — only PDF and DOCX are accepted.")
                if len(data) > settings_cap:
                    raise ValueError(f"File exceeds the {size_cap_mb} MB size limit.")
                text = extract_text(f.filename, f.content_type, data)
                parsed = parse_resume(text)
                stored = f"{uuid.uuid4().hex}{ext}"
                with open(UPLOAD_DIR / stored, "wb") as out:
                    out.write(data)
                cand = Candidate(
                    name=parsed["name"], email=parsed["email"], phone=parsed["phone"],
                    job_id=job.id if job else None,
                    education=parsed["education"], experience=parsed["experience"],
                    skills=parsed["skills"], certifications=parsed["certifications"],
                    projects=parsed["projects"], job_titles=parsed["job_titles"],
                    total_years_experience=parsed["total_years_experience"],
                    raw_text=text[:200000], resume_filename=stored,
                    resume_original_name=(f.filename or "")[:255],
                    resume_content_type=f.content_type or "",
                    parse_warnings=parsed["warnings"], screening_status="new",
                    created_at=datetime.utcnow())
                db.add(cand)
                db.commit()
                _log_event(db, cand.id, "uploaded",
                           f"Resume '{f.filename}' parsed successfully "
                           f"({len(parsed['skills'])} skills, {parsed['total_years_experience']} yrs experience).",
                           _actor(recruiter))
                db.commit()
                results.append({"filename": f.filename, "ok": True,
                                "candidate_id": cand.id,
                                "warnings": parsed["warnings"]})
            except ValueError as e:
                results.append({"filename": f.filename, "ok": False, "error": str(e)})
            except Exception as e:
                results.append({"filename": f.filename, "ok": False,
                                "error": f"Parsing failed: {e}"})
        return {"results": results}
    finally:
        db.close()


@router.get("")
def list_candidates(
    job_id: int | None = None,
    status: str | None = None,
    skill: str | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    min_experience: float | None = None,
    search: str | None = None,
    recruiter: object = Depends(get_current_recruiter),
):
    from ..database import ScreeningResult
    db = SessionLocal()
    try:
        q = db.query(Candidate).order_by(Candidate.created_at.desc())
        if job_id:
            q = q.filter(Candidate.job_id == job_id)
        if status:
            q = q.filter(Candidate.screening_status == status)
        rows = q.all()
        latest_scores = {}
        for sr in db.query(ScreeningResult).order_by(ScreeningResult.created_at).all():
            latest_scores[sr.candidate_id] = sr.overall_score

        out = []
        for c in rows:
            score = latest_scores.get(c.id)
            if min_score is not None and (score is None or score < min_score):
                continue
            if max_score is not None and (score is None or score > max_score):
                continue
            if min_experience is not None and c.total_years_experience < min_experience:
                continue
            if skill and not any(skill.lower() in s.lower() for s in (c.skills or [])):
                continue
            if search:
                hay = f"{c.name} {c.email}".lower()
                if search.lower() not in hay:
                    continue
            out.append(_candidate_summary(c, score, db))
        return out
    finally:
        db.close()


@router.get("/{candidate_id}")
def get_candidate(candidate_id: int, recruiter: object = Depends(get_current_recruiter)):
    from ..database import BiasWarning, ScreeningResult
    db = SessionLocal()
    try:
        c = db.query(Candidate).get(candidate_id)
        if not c:
            raise HTTPException(status_code=404, detail="Candidate not found")
        latest = (db.query(ScreeningResult)
                  .filter(ScreeningResult.candidate_id == candidate_id)
                  .order_by(ScreeningResult.created_at.desc()).first())
        job = db.query(Job).get(c.job_id) if c.job_id else None
        bias_flags = []
        if latest and job:
            bias_flags = candidate_consistency_flags(c, latest)
        return {
            **_candidate_summary(c, latest.overall_score if latest else None, db),
            "education": c.education, "experience": c.experience,
            "certifications": c.certifications, "projects": c.projects,
            "job_titles": c.job_titles, "parse_warnings": c.parse_warnings,
            "raw_text": c.raw_text[:20000],
            "resume_original_name": c.resume_original_name,
            "latest_screening": _screening_dict(latest) if latest else None,
            "screening_history": [_screening_dict(sr) for sr in
                                  db.query(ScreeningResult)
                                  .filter(ScreeningResult.candidate_id == candidate_id)
                                  .order_by(ScreeningResult.created_at.desc()).all()],
            "notes": [{"id": n.id, "author": n.author, "body": n.body,
                       "created_at": n.created_at.isoformat() + "Z"}
                      for n in sorted(c.notes, key=lambda n: n.created_at, reverse=True)],
            "events": [{"id": e.id, "actor": e.actor, "event_type": e.event_type,
                        "detail": e.detail, "created_at": e.created_at.isoformat() + "Z"}
                       for e in sorted(c.events, key=lambda e: e.created_at, reverse=True)],
            "bias_flags": bias_flags,
            "job": {"id": job.id, "title": job.title} if job else None,
        }
    finally:
        db.close()


@router.post("/{candidate_id}/notes")
def add_note(candidate_id: int, note: NoteIn, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        c = db.query(Candidate).get(candidate_id)
        if not c:
            raise HTTPException(status_code=404, detail="Candidate not found")
        if not (note.body or "").strip():
            raise HTTPException(status_code=422, detail="Note cannot be empty")
        n = RecruiterNote(candidate_id=candidate_id, author=_actor(recruiter),
                          body=note.body.strip(), created_at=datetime.utcnow())
        db.add(n)
        _log_event(db, candidate_id, "note", "Recruiter note added.", _actor(recruiter))
        db.commit()
        return {"id": n.id, "author": n.author, "body": n.body,
                "created_at": n.created_at.isoformat() + "Z"}
    finally:
        db.close()


@router.post("/{candidate_id}/decision")
def decide(candidate_id: int, decision: DecisionIn, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        c = db.query(Candidate).get(candidate_id)
        if not c:
            raise HTTPException(status_code=404, detail="Candidate not found")
        if decision.decision not in ("shortlisted", "rejected", "new"):
            raise HTTPException(status_code=422, detail="Invalid decision")
        c.screening_status = decision.decision
        detail = f"Decision: {decision.decision}" + (f" — {decision.reason}" if decision.reason else "")
        _log_event(db, candidate_id, decision.decision, detail, _actor(recruiter))
        db.commit()
        return {"ok": True, "screening_status": c.screening_status}
    finally:
        db.close()


@router.delete("/{candidate_id}")
def delete_candidate(candidate_id: int, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        c = db.query(Candidate).get(candidate_id)
        if not c:
            raise HTTPException(status_code=404, detail="Candidate not found")
        fname = c.resume_filename
        db.query(Candidate).filter(Candidate.id == candidate_id).delete()
        db.commit()
        if fname:
            p = UPLOAD_DIR / fname
            if p.exists():
                try:
                    os.remove(p)
                except OSError:
                    pass
        return {"ok": True}
    finally:
        db.close()


@router.get("/{candidate_id}/resume")
def get_resume(candidate_id: int, token: str = "",
               recruiter: object = Depends(get_current_recruiter)):
    """Authenticated resume download (also supports ?token= for browser navigation)."""
    from fastapi import Response
    db = SessionLocal()
    try:
        c = db.query(Candidate).get(candidate_id)
        if not c or not c.resume_filename:
            raise HTTPException(status_code=404, detail="Resume not found")
        p = UPLOAD_DIR / c.resume_filename
        if not p.exists():
            raise HTTPException(status_code=404, detail="Resume file missing")
        media = "application/pdf" if c.resume_filename.endswith(".pdf") else \
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        with open(p, "rb") as f:
            data = f.read()
        dispo = "inline" if media == "application/pdf" else "attachment"
        return Response(content=data, media_type=media,
                        headers={"Content-Disposition": f'{dispo}; filename="{c.resume_original_name or "resume"}"',
                                 "Cache-Control": "private, no-store"})
    finally:
        db.close()


def _candidate_summary(c: Candidate, score, db) -> dict:
    from ..database import Job
    job = db.query(Job).get(c.job_id) if c.job_id else None
    return {
        "id": c.id, "name": c.name, "email": c.email, "phone": c.phone,
        "job_id": c.job_id,
        "job_title": job.title if job else None,
        "skills": (c.skills or [])[:12],
        "total_years_experience": c.total_years_experience,
        "screening_status": c.screening_status,
        "upload_date": c.created_at.isoformat() + "Z",
        "match_score": score,
        "has_resume": bool(c.resume_filename),
    }


def _screening_dict(sr) -> dict:
    if sr is None:
        return None
    return {
        "id": sr.id, "job_id": sr.job_id,
        "overall_score": sr.overall_score,
        "skills_score": sr.skills_score, "experience_score": sr.experience_score,
        "education_score": sr.education_score, "projects_score": sr.projects_score,
        "keywords_score": sr.keywords_score, "skills_match_pct": sr.skills_match_pct,
        "weights_used": sr.weights_used, "matched_skills": sr.matched_skills,
        "missing_skills": sr.missing_skills, "strengths": sr.strengths,
        "areas_for_review": sr.areas_for_review, "needs_review": sr.needs_review,
        "created_at": sr.created_at.isoformat() + "Z",
    }
