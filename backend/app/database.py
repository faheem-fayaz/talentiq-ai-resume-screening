import json
import os
from pathlib import Path

from sqlalchemy import (
    JSON, Column, DateTime, Float, ForeignKey, Integer, String, Text, create_engine)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

DATA_DIR = Path(os.environ.get("TALENTIQ_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
UPLOAD_DIR = Path(os.environ.get("TALENTIQ_UPLOAD_DIR", Path(__file__).resolve().parents[1] / "uploads" / "resumes"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "talentiq.db"
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Recruiter(Base):
    __tablename__ = "recruiters"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    name = Column(String(255), nullable=False, default="Recruiter")
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, nullable=False)


class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True)
    title = Column(String(255), nullable=False)
    department = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    required_skills = Column(JSON, nullable=False, default=list)      # list[str]
    preferred_skills = Column(JSON, nullable=False, default=list)     # list[str]
    min_years_experience = Column(Integer, nullable=False, default=0)
    required_education = Column(String(255), nullable=False, default="")
    keywords = Column(JSON, nullable=False, default=list)             # job-specific keywords
    status = Column(String(32), nullable=False, default="open")       # open | closed
    bias_analyzed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False)
    updated_at = Column(DateTime, nullable=False)

    candidates = relationship("Candidate", back_populates="job")


class Candidate(Base):
    __tablename__ = "candidates"
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False, default="Unknown")
    email = Column(String(255), nullable=False, default="")
    phone = Column(String(64), nullable=False, default="")
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=True)
    education = Column(JSON, nullable=False, default=list)        # list[dict]
    experience = Column(JSON, nullable=False, default=list)       # list[dict]
    skills = Column(JSON, nullable=False, default=list)           # list[str]
    certifications = Column(JSON, nullable=False, default=list)   # list[str]
    projects = Column(JSON, nullable=False, default=list)         # list[dict]
    job_titles = Column(JSON, nullable=False, default=list)       # list[str]
    total_years_experience = Column(Float, nullable=False, default=0.0)
    raw_text = Column(Text, nullable=False, default="")
    resume_filename = Column(String(255), nullable=False, default="")   # stored (uuid) name
    resume_original_name = Column(String(255), nullable=False, default="")
    resume_content_type = Column(String(128), nullable=False, default="")
    parse_warnings = Column(JSON, nullable=False, default=list)   # list[str] honest gaps
    screening_status = Column(String(32), nullable=False, default="new")  # new|screened|shortlisted|rejected
    created_at = Column(DateTime, nullable=False)

    job = relationship("Job", back_populates="candidates")
    screening_results = relationship("ScreeningResult", back_populates="candidate",
                                     cascade="all, delete-orphan")
    notes = relationship("RecruiterNote", back_populates="candidate",
                         cascade="all, delete-orphan")
    events = relationship("ScreeningEvent", back_populates="candidate",
                          cascade="all, delete-orphan")


class ScreeningResult(Base):
    __tablename__ = "screening_results"
    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False)
    overall_score = Column(Float, nullable=False)
    skills_score = Column(Float, nullable=False)
    experience_score = Column(Float, nullable=False)
    education_score = Column(Float, nullable=False)
    projects_score = Column(Float, nullable=False)
    keywords_score = Column(Float, nullable=False)
    skills_match_pct = Column(Float, nullable=False, default=0.0)
    weights_used = Column(JSON, nullable=False, default=dict)
    matched_skills = Column(JSON, nullable=False, default=list)
    missing_skills = Column(JSON, nullable=False, default=list)
    strengths = Column(JSON, nullable=False, default=list)
    areas_for_review = Column(JSON, nullable=False, default=list)
    needs_review = Column(JSON, nullable=False, default=list)     # missing/inconsistent data flags
    created_at = Column(DateTime, nullable=False)

    candidate = relationship("Candidate", back_populates="screening_results")
    job = relationship("Job")


class BiasWarning(Base):
    __tablename__ = "bias_warnings"
    id = Column(Integer, primary_key=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=True)
    screening_result_id = Column(Integer, ForeignKey("screening_results.id"), nullable=True)
    matched_text = Column(String(500), nullable=False, default="")
    risk_category = Column(String(64), nullable=False)            # age|gender|disability|cultural|physical|other|data
    explanation = Column(Text, nullable=False, default="")
    suggestion = Column(Text, nullable=False, default="")
    status = Column(String(32), nullable=False, default="pending")  # pending|reviewed|dismissed
    source = Column(String(32), nullable=False, default="job_description")  # job_description|screening
    created_at = Column(DateTime, nullable=False)


class RecruiterNote(Base):
    __tablename__ = "recruiter_notes"
    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False)
    author = Column(String(255), nullable=False, default="Recruiter")
    body = Column(Text, nullable=False)
    created_at = Column(DateTime, nullable=False)

    candidate = relationship("Candidate", back_populates="notes")


class ScreeningEvent(Base):
    """Audit trail: parsing, screening, decisions."""
    __tablename__ = "screening_events"
    id = Column(Integer, primary_key=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=True)
    actor = Column(String(255), nullable=False, default="System")
    event_type = Column(String(64), nullable=False)   # uploaded|parsed|screened|shortlisted|rejected|note|report
    detail = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False)

    candidate = relationship("Candidate", back_populates="events")


class AppSettings(Base):
    __tablename__ = "app_settings"
    id = Column(Integer, primary_key=True)          # single row, id=1
    weights = Column(JSON, nullable=False, default=dict)
    file_size_cap_mb = Column(Integer, nullable=False, default=10)
    updated_at = Column(DateTime, nullable=False)


DEFAULT_WEIGHTS = {
    "skills": 40, "experience": 25, "education": 15, "projects": 10, "keywords": 10,
}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from sqlalchemy import inspect
    Base.metadata.create_all(engine)
    inspector = inspect(engine)
    # lightweight migrations for newly added columns
    existing = {t: {c["name"] for c in inspector.get_columns(t)} for t in inspector.get_table_names()}
    with engine.begin() as conn:
        if "jobs" in existing:
            for col, ddl in [("keywords", "JSON DEFAULT '[]'"), ("bias_analyzed_at", "DATETIME")]:
                if col not in existing["jobs"]:
                    conn.exec_driver_sql(f"ALTER TABLE jobs ADD COLUMN {col} {ddl}")
        if "screening_results" in existing and "needs_review" not in existing["screening_results"]:
            conn.exec_driver_sql("ALTER TABLE screening_results ADD COLUMN needs_review JSON DEFAULT '[]'")
    from datetime import datetime
    db = SessionLocal()
    try:
        if not db.query(Recruiter).first():
            from .services.auth import hash_password
            db.add(Recruiter(email="recruiter@talentiq.local", name="Recruiter",
                             password_hash=hash_password("talentiq123"),
                             created_at=datetime.utcnow()))
        s = db.query(AppSettings).first()
        if not s:
            db.add(AppSettings(id=1, weights=dict(DEFAULT_WEIGHTS),
                               file_size_cap_mb=10, updated_at=datetime.utcnow()))
        db.commit()
    finally:
        db.close()
