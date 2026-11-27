"""Analytics + reports endpoints. All numbers come from real stored data."""
import csv
import io
from datetime import datetime

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func

from ..database import (BiasWarning, Candidate, Job, ScreeningEvent, ScreeningResult,
                        SessionLocal)
from ..dependencies import get_current_recruiter

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("")
def analytics(recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        n_candidates = db.query(Candidate).count()
        n_jobs = db.query(Job).count()
        open_jobs = db.query(Job).filter(Job.status == "open").count()
        statuses = dict(db.query(Candidate.screening_status, func.count(Candidate.id))
                        .group_by(Candidate.screening_status).all())

        latest_scores = {}
        for sr in db.query(ScreeningResult).order_by(ScreeningResult.created_at).all():
            latest_scores[sr.candidate_id] = sr
        scores = [s.overall_score for s in latest_scores.values()]
        avg_score = round(sum(scores) / len(scores), 1) if scores else None
        buckets = {"0-20": 0, "21-40": 0, "41-60": 0, "61-80": 0, "81-100": 0}
        for s in scores:
            key = "0-20" if s <= 20 else "21-40" if s <= 40 else "41-60" if s <= 60 \
                else "61-80" if s <= 80 else "81-100"
            buckets[key] += 1

        matched_freq, missing_freq = {}, {}
        for sr in latest_scores.values():
            for sk in (sr.matched_skills or []):
                matched_freq[sk] = matched_freq.get(sk, 0) + 1
            for sk in (sr.missing_skills or []):
                missing_freq[sk] = missing_freq.get(sk, 0) + 1
        top_matched = sorted(matched_freq.items(), key=lambda x: -x[1])[:10]
        top_missing = sorted(missing_freq.items(), key=lambda x: -x[1])[:10]

        bias_counts = dict(db.query(BiasWarning.risk_category, func.count(BiasWarning.id))
                           .group_by(BiasWarning.risk_category).all())
        bias_by_status = dict(db.query(BiasWarning.status, func.count(BiasWarning.id))
                              .group_by(BiasWarning.status).all())
        n_bias = db.query(BiasWarning).count()

        recent = (db.query(ScreeningEvent)
                  .order_by(ScreeningEvent.created_at.desc()).limit(12).all())
        return {
            "resumes_processed": n_candidates,
            "jobs_total": n_jobs, "jobs_open": open_jobs,
            "status_counts": statuses,
            "shortlisted": statuses.get("shortlisted", 0),
            "rejected": statuses.get("rejected", 0),
            "avg_score": avg_score,
            "score_distribution": buckets,
            "top_matched_skills": [{"skill": k, "count": v} for k, v in top_matched],
            "top_missing_skills": [{"skill": k, "count": v} for k, v in top_missing],
            "bias_warnings_total": n_bias,
            "bias_by_category": bias_counts,
            "bias_by_status": bias_by_status,
            "recent_activity": [{"actor": e.actor, "event_type": e.event_type,
                                 "detail": e.detail,
                                 "candidate_id": e.candidate_id,
                                 "created_at": e.created_at.isoformat() + "Z"}
                                for e in recent],
        }
    finally:
        db.close()


@router.get("/summary.csv")
def summary_csv(recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["TalentIQ screening summary", datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")])
        w.writerow([])
        w.writerow(["Resumes processed", db.query(Candidate).count()])
        scores = [s.overall_score for s in db.query(ScreeningResult).all()]
        w.writerow(["Screening runs", len(scores)])
        w.writerow(["Average score", round(sum(scores) / len(scores), 1) if scores else "-"])
        w.writerow(["Shortlisted", db.query(Candidate).filter_by(screening_status="shortlisted").count()])
        w.writerow(["Rejected", db.query(Candidate).filter_by(screening_status="rejected").count()])
        w.writerow(["Bias warnings", db.query(BiasWarning).count()])
        w.writerow([])
        w.writerow(["Candidate", "Job", "Overall score", "Skills", "Experience (yrs)", "Status"])
        for c in db.query(Candidate).all():
            job = db.query(Job).get(c.job_id) if c.job_id else None
            sr = (db.query(ScreeningResult)
                  .filter(ScreeningResult.candidate_id == c.id)
                  .order_by(ScreeningResult.created_at.desc()).first())
            w.writerow([c.name, job.title if job else "-", sr.overall_score if sr else "-",
                        ", ".join((c.skills or [])[:8]), c.total_years_experience,
                        c.screening_status])
        return Response(content=out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="talentiq-summary.csv"'})
    finally:
        db.close()


@router.get("/candidates/{candidate_id}/report.csv")
def candidate_report(candidate_id: int, recruiter: object = Depends(get_current_recruiter)):
    db = SessionLocal()
    try:
        c = db.query(Candidate).get(candidate_id)
        if not c:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Candidate not found")
        job = db.query(Job).get(c.job_id) if c.job_id else None
        sr = (db.query(ScreeningResult)
              .filter(ScreeningResult.candidate_id == c.id)
              .order_by(ScreeningResult.created_at.desc()).first())
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["TalentIQ candidate screening report"])
        w.writerow(["Generated", datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")])
        w.writerow([])
        w.writerow(["Name", c.name])
        w.writerow(["Email", c.email or "unknown"])
        w.writerow(["Phone", c.phone or "unknown"])
        w.writerow(["Applied position", job.title if job else "unassigned"])
        w.writerow(["Status", c.screening_status])
        w.writerow([])
        if sr:
            w.writerow(["Overall match score", sr.overall_score])
            w.writerow(["Skills match %", sr.skills_match_pct])
            w.writerow(["Experience score", sr.experience_score])
            w.writerow(["Education score", sr.education_score])
            w.writerow(["Projects score", sr.projects_score])
            w.writerow(["Keywords score", sr.keywords_score])
            w.writerow(["Matched skills", ", ".join(sr.matched_skills or [])])
            w.writerow(["Missing required skills", ", ".join(sr.missing_skills or [])])
            w.writerow([])
            w.writerow(["Strengths"])
            for s in (sr.strengths or []):
                w.writerow([f"- {s}"])
            w.writerow(["Areas requiring further evaluation"])
            for s in (sr.areas_for_review or []):
                w.writerow([f"- {s}"])
            w.writerow(["Needs review (missing/inconsistent data)"])
            for s in (sr.needs_review or []):
                w.writerow([f"- {s}"])
        w.writerow([])
        w.writerow(["Recruiter notes"])
        for n in sorted(c.notes, key=lambda n: n.created_at):
            w.writerow([n.created_at.strftime("%Y-%m-%d %H:%M"), n.author, n.body])
        w.writerow([])
        w.writerow(["Screening history"])
        for e in sorted(c.events, key=lambda e: e.created_at):
            w.writerow([e.created_at.strftime("%Y-%m-%d %H:%M"), e.actor, e.event_type, e.detail])
        w.writerow([])
        w.writerow(["Disclaimer: scores are transparent, rule-based decision support for human "
                    "review, not automated hiring decisions. Protected characteristics are excluded "
                    "from scoring; the system is not guaranteed bias-free."])
        fname = (c.name or "candidate").replace(" ", "_").lower()
        return Response(content=out.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="report-{fname}.csv"'})
    finally:
        db.close()
