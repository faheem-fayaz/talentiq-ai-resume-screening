"""Backend API tests for TalentIQ (run: cd backend && python3 -m pytest ../tests -q)."""
import io
import os
import tempfile

os.environ.setdefault("TALENTIQ_DATA_DIR", tempfile.mkdtemp())
os.environ.setdefault("TALENTIQ_UPLOAD_DIR", tempfile.mkdtemp())

import fitz
import docx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import UPLOAD_DIR
from app.services.scoring import normalize_weights
from app.services.parser import parse_resume
from app.services.bias import analyze_job_description


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def auth(client):
    r = client.post("/api/auth/login",
                    json={"email": "recruiter@talentiq.local", "password": "talentiq123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def make_pdf(name, email, phone, degree, school, title, company, dates, highlight, skills, projects=""):
    pdf = fitz.open()
    page = pdf.new_page()
    y = 60
    lines = [name, email + " | " + phone, "", "Education", f"{degree}, {school}", "",
             "Work Experience", f"{title} - {company} ({dates})", highlight]
    if projects:
        lines += ["", "Projects", projects]
    lines += ["", "Skills", skills]
    for line in lines:
        page.insert_text((50, y), line)
        y += 20
    return pdf.tobytes()


@pytest.fixture(scope="module")
def job_id(client, auth):
    r = client.post("/api/jobs", headers=auth, json={
        "title": "Senior Backend Engineer", "department": "Engineering",
        "description": "Senior engineer to lead complex backend work. Must have Python, FastAPI, PostgreSQL. "
                       "Nice to have Docker. 5+ years experience required. Bachelor's degree required.",
        "required_skills": ["python", "fastapi", "postgresql"],
        "preferred_skills": ["docker"], "min_years_experience": 5,
        "required_education": "Bachelor's degree", "keywords": ["backend", "microservices"]})
    assert r.status_code == 200
    return r.json()["id"]


@pytest.fixture(scope="module")
def candidates(client, auth, job_id):
    strong = make_pdf("Aisha Rahman", "aisha@example.com", "+44 7700 900123",
                      "BSc Computer Science", "University of Manchester, 2019",
                      "Backend Engineer", "TechCo", "Jan 2020 - Present",
                      "Built FastAPI microservices and PostgreSQL schemas.",
                      "Python, FastAPI, PostgreSQL, Docker, React",
                      projects="Payments Platform: built a FastAPI-based payments pipeline")
    twin = make_pdf("Totally Different Name", "twin@example.com", "+44 7700 900999",
                    "BSc Computer Science", "University of Manchester, 2019",
                    "Backend Engineer", "TechCo", "Jan 2020 - Present",
                    "Built FastAPI microservices and PostgreSQL schemas.",
                    "Python, FastAPI, PostgreSQL, Docker, React",
                    projects="Payments Platform: built a FastAPI-based payments pipeline")
    d = docx.Document()
    for p in ["Tom Brown", "tom@example.com | +1 555 111 2222", "", "Education",
              "BA History, Somewhere College, 2018", "", "Work Experience",
              "Sales Assistant - ShopCo (Jun 2021 - Jan 2023)", "Helped customers.", "", "Skills",
              "Communication, Excel"]:
        d.add_paragraph(p)
    buf = io.BytesIO()
    d.save(buf)
    r = client.post(f"/api/candidates/upload?job_id={job_id}", headers=auth, files=[
        ("files", ("aisha.pdf", strong, "application/pdf")),
        ("files", ("twin.pdf", twin, "application/pdf")),
        ("files", ("tom.docx", buf.getvalue(),
                   "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
    ])
    assert r.status_code == 200
    results = r.json()["results"]
    assert all(x["ok"] for x in results), results
    return [x["candidate_id"] for x in results]


# ---------- unit tests ----------

def test_normalize_weights_sums_to_100():
    assert sum(normalize_weights({"skills": 40, "experience": 25, "education": 15,
                                  "projects": 10, "keywords": 10}).values()) == pytest.approx(100)
    scaled = normalize_weights({"skills": 60, "experience": 20, "education": 10,
                                "projects": 5, "keywords": 5})
    assert sum(scaled.values()) == pytest.approx(100)
    assert normalize_weights({})  # falls back to defaults


def test_parser_extraction():
    text = ("Jane Doe\njane@corp.com | +1 555 222 3333\n\nEducation\n"
            "MSc Computer Science, MIT, 2020\n\nWork Experience\n"
            "ML Engineer - Acme (Mar 2019 - Present)\nBuilt NLP pipelines.\n\n"
            "Skills\nPython, PyTorch, NLP, Docker\n\nProjects\nChatBot: customer support bot\n")
    r = parse_resume(text)
    assert r["name"] == "Jane Doe"
    assert r["email"] == "jane@corp.com"
    assert r["phone"].startswith("+1")
    assert any("Master" in (e.get("degree") or "") for e in r["education"])
    assert r["total_years_experience"] > 0
    assert {"python", "pytorch", "nlp", "docker"} <= set(r["skills"])
    assert "ML Engineer" in r["job_titles"]


def test_bias_lexicon_flags():
    class FakeJob:
        title = "Salesman"
        description = "Young and energetic salesman. Native English speaker required. Able-bodied."
        required_skills = ["python"]
        min_years_experience = 12
        required_education = ""
    warnings = analyze_job_description(FakeJob())
    cats = {w["risk_category"] for w in warnings}
    assert {"age", "gender", "cultural", "disability"} <= cats
    assert all(w["suggestion"] for w in warnings)
    assert all(w["explanation"] for w in warnings)


# ---------- integration tests ----------

def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_auth_required(client):
    assert client.get("/api/candidates").status_code == 401
    assert client.post("/api/auth/login", json={"email": "recruiter@talentiq.local",
                                                "password": "wrong"}).status_code == 401


def test_requirement_extraction(client, auth):
    r = client.post("/api/jobs/extract-requirements", headers=auth, json={
        "description": "Must have React and TypeScript. Nice to have GraphQL. "
                       "3+ years of experience. Master's degree preferred."})
    assert r.status_code == 200
    d = r.json()
    assert "react" in d["required_skills"] and "typescript" in d["required_skills"]
    assert "graphql" in d["preferred_skills"]
    assert d["min_years_experience"] == 3
    assert "Master" in d["required_education"]


def test_screening_ranks_and_excludes_identity(client, auth, job_id, candidates):
    strong_id, twin_id, weak_id = candidates
    r = client.post("/api/screening/run", headers=auth,
                    json={"job_id": job_id, "candidate_ids": [strong_id, twin_id, weak_id]})
    assert r.status_code == 200
    results = r.json()["results"]
    scores = {x["candidate"]["id"]: x["overall_score"] for x in results}
    # identity-blind: identical resumes, different names -> identical scores
    assert scores[strong_id] == scores[twin_id]
    # ranking order: strong above weak
    assert scores[strong_id] > scores[weak_id]
    # ranked highest first
    ordered = [x["overall_score"] for x in results]
    assert ordered == sorted(ordered, reverse=True)
    top = results[0]
    assert "missing_skills" in top and "matched_skills" in top
    ranking = client.get(f"/api/screening/job/{job_id}", headers=auth).json()
    assert ranking["results"][0]["weights_used"]["skills"] == pytest.approx(40)
    # custom weights normalized
    r2 = client.post("/api/screening/run", headers=auth,
                     json={"job_id": job_id, "candidate_ids": [strong_id],
                           "weights": {"skills": 60, "experience": 20, "education": 10,
                                       "projects": 5, "keywords": 5}})
    assert r2.status_code == 200
    assert sum(r2.json()["weights_used"].values()) == pytest.approx(100)


def test_decision_note_history_and_report(client, auth, candidates):
    cid = candidates[0]
    r = client.post(f"/api/candidates/{cid}/decision", headers=auth,
                    json={"decision": "shortlisted", "reason": "Strong fit"})
    assert r.status_code == 200 and r.json()["screening_status"] == "shortlisted"
    r = client.post(f"/api/candidates/{cid}/notes", headers=auth, json={"body": "Verify certs."})
    assert r.status_code == 200
    detail = client.get(f"/api/candidates/{cid}", headers=auth).json()
    types = [e["event_type"] for e in detail["events"]]
    assert "shortlisted" in types and "note" in types
    shortlist_event = next(e for e in detail["events"] if e["event_type"] == "shortlisted")
    assert shortlist_event["actor"] and shortlist_event["created_at"]
    r = client.get(f"/api/analytics/candidates/{cid}/report.csv", headers=auth)
    assert r.status_code == 200 and "Overall match score" in r.text


def test_resume_download_is_private(client, auth, candidates):
    cid = candidates[0]
    ok = client.get(f"/api/candidates/{cid}/resume", headers=auth)
    assert ok.status_code == 200
    denied = client.get(f"/api/candidates/{cid}/resume")
    assert denied.status_code == 401


def test_upload_rejects_bad_files(client, auth, job_id):
    r = client.post(f"/api/candidates/upload?job_id={job_id}", headers=auth, files=[
        ("files", ("notapdf.pdf", b"garbage not a pdf", "application/pdf")),
        ("files", ("wrong.txt", b"hello", "text/plain")),
    ])
    assert r.status_code == 200
    results = r.json()["results"]
    assert not results[0]["ok"] and "corrupted" in results[0]["error"].lower()
    assert not results[1]["ok"] and "Unsupported" in results[1]["error"]


def test_bias_analysis_persists_status(client, auth):
    # biased description so the analyzer definitely produces warnings
    r = client.post("/api/jobs", headers=auth, json={
        "title": "Salesman", "description": "Young and energetic salesman. Must have Python.",
        "required_skills": ["python"], "min_years_experience": 12})
    jid = r.json()["id"]
    r = client.post(f"/api/jobs/{jid}/bias-analysis", headers=auth)
    assert r.status_code == 200
    warnings = r.json()["warnings"]
    assert len(warnings) > 0
    wid = warnings[0]["id"]
    r = client.patch(f"/api/bias/{wid}/status", headers=auth, json={"status": "reviewed"})
    assert r.status_code == 200 and r.json()["status"] == "reviewed"


def test_analytics_real_and_csv(client, auth):
    a = client.get("/api/analytics", headers=auth).json()
    assert a["resumes_processed"] >= 3
    assert a["avg_score"] is not None
    assert a["shortlisted"] >= 1
    r = client.get("/api/analytics/summary.csv", headers=auth)
    assert r.status_code == 200 and "Candidate" in r.text


def test_job_delete_and_candidate_delete(client, auth, job_id, candidates):
    weak_id = candidates[2]
    r = client.delete(f"/api/candidates/{weak_id}", headers=auth)
    assert r.status_code == 200
    assert client.get("/api/candidates", headers=auth,
                      params={"search": "Tom Brown"}).json() == []
    r = client.post("/api/jobs", headers=auth, json={"title": "Temp Job"})
    tid = r.json()["id"]
    assert client.delete(f"/api/jobs/{tid}", headers=auth).status_code == 200
    assert client.get(f"/api/jobs/{tid}", headers=auth).status_code == 404


def test_settings_roundtrip(client, auth):
    r = client.put("/api/settings", headers=auth,
                   json={"weights": {"skills": 50, "experience": 20, "education": 15,
                                     "projects": 10, "keywords": 5}, "file_size_cap_mb": 12})
    assert r.status_code == 200
    assert sum(r.json()["weights"].values()) == pytest.approx(100)
    assert r.json()["file_size_cap_mb"] == 12
    r = client.put("/api/settings", headers=auth,
                   json={"weights": {"skills": 40, "experience": 25, "education": 15,
                                     "projects": 10, "keywords": 10}, "file_size_cap_mb": 10})
    assert r.status_code == 200
