"""Transparent weighted candidate-to-job scoring.

Structural fairness guarantee: the scorer receives ONLY whitelisted
non-protected features (skills, experience entries, education, projects,
raw keyword text). Candidate name, contact info, and any other personal
fields are deliberately not passed in and cannot influence scores.

Fully deterministic and rule-based — results are decision support for
human review, never an automated hiring decision.
"""
import re

DEFAULT_WEIGHTS = {"skills": 40, "experience": 25, "education": 15,
                   "projects": 10, "keywords": 10}
COMPONENT_KEYS = ("skills", "experience", "education", "projects", "keywords")

DEGREE_RANK = {"None": 0, "Associate degree / Diploma": 1, "Bachelor's degree": 2,
               "Master's degree": 3, "PhD": 4}

TITLE_KEYWORDS = ["engineer", "developer", "analyst", "scientist", "architect",
                  "manager", "consultant", "administrator", "designer", "lead",
                  "specialist", "programmer", "devops", "intern"]


def normalize_weights(weights: dict) -> dict:
    """Clamp to >=0 and rescale so the components sum to exactly 100."""
    clean = {}
    for k in COMPONENT_KEYS:
        try:
            clean[k] = max(0.0, float(weights.get(k, 0)))
        except (TypeError, ValueError):
            clean[k] = 0.0
    total = sum(clean.values())
    if total <= 0:
        clean = dict(DEFAULT_WEIGHTS)
        total = sum(clean.values())
    return {k: round(v * 100.0 / total, 4) for k, v in clean.items()}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9+#. ]", " ", (s or "").lower())


def _skill_hit(skill: str, candidate_skills: list, text: str) -> bool:
    sk = skill.strip().lower()
    if not sk:
        return False
    for cs in candidate_skills:
        c = cs.strip().lower()
        if c == sk or (len(sk) > 3 and (sk in c or c in sk)):
            return True
    pat = re.escape(sk).replace(r"\ ", r"[\s./-]?")
    return bool(re.search(r"(?<![a-z0-9+#])" + pat + r"(?![a-z0-9+#])", text.lower()))


def score_skills(job, feats) -> dict:
    required = [s for s in (job.required_skills or []) if s.strip()]
    preferred = [s for s in (job.preferred_skills or []) if s.strip()]
    text = feats.get("text", "")
    have = feats.get("skills", [])
    matched_req = [s for s in required if _skill_hit(s, have, text)]
    matched_pref = [s for s in preferred if _skill_hit(s, have, text)]
    missing = [s for s in required if s not in matched_req]

    total = len(required) + len(preferred)
    if total == 0:
        pct = 100.0 if (have or text.strip()) else 0.0
    else:
        pct = 100.0 * (len(matched_req) + 0.6 * len(matched_pref)) / \
              (len(required) + 0.6 * len(preferred))
    notes = []
    if not required and not preferred:
        notes.append("The job defines no required or preferred skills — skills score is based on resume completeness only.")
    return {
        "score": round(min(pct, 100.0), 1),
        "skills_match_pct": round(min(pct, 100.0), 1),
        "matched": matched_req + matched_pref,
        "missing": missing,
        "notes": notes,
    }


def score_experience(job, feats) -> dict:
    years = float(feats.get("total_years_experience") or 0)
    min_years = float(job.min_years_experience or 0)
    titles = [t.lower() for t in feats.get("job_titles", [])]
    desc = _norm(job.description or "")

    if min_years <= 0:
        base = 100.0 if years > 0 else 55.0
    elif years <= 0:
        base = 15.0
    else:
        base = min(100.0, 100.0 * years / min_years)

    # relevance boost: title keywords that also appear in the job description
    relevant = [t for t in titles if t and any(
        kw in desc for kw in _norm(t).split() if len(kw) > 3)]
    if titles:
        base = min(100.0, base + 5.0 * (len(relevant) / len(titles)))

    notes = []
    if years <= 0:
        notes.append("No work experience dates could be parsed — experience score is conservative and needs human review.")
    return {
        "score": round(base, 1),
        "years": years,
        "min_years": min_years,
        "relevant_titles": relevant,
        "notes": notes,
    }


def _detect_degree(text: str) -> str:
    for pat, lvl in [(r"\bph\.?d\b|\bdoctorate\b", "PhD"),
                     (r"\bm\.?sc\b|\bmaster|\bmba\b|\bm\.?eng\b", "Master's degree"),
                     (r"\bb\.?sc\b|\bbachelor|\bb\.?eng\b|\bb\.?tech\b", "Bachelor's degree"),
                     (r"\bassociate|\bdiploma\b", "Associate degree / Diploma")]:
        if re.search(pat, text or "", re.IGNORECASE):
            return lvl
    return "None"


def score_education(job, feats) -> dict:
    req = (job.required_education or "").strip()
    edu = feats.get("education", [])
    found = _detect_degree(" ".join(
        (e.get("degree") or "") + " " + (e.get("institution") or "") for e in edu))
    if not req:
        score = 100.0 if found != "None" else 60.0
        note = "" if found != "None" else "No education detected, but the job does not require a specific level."
    else:
        target_rank = None
        for lvl in DEGREE_RANK:
            token = lvl.split()[0].lower().rstrip("'s").rstrip(".")
            key = {"phd": "phd", "master": "master", "bachelor": "bachelor",
                   "associate": "associate", "none": None}.get(token)
            if key and key in req.lower():
                target_rank = DEGREE_RANK[lvl]
                break
        if target_rank is None:
            # match by raw keyword presence in requirement text
            target_rank = 2 if re.search(r"bachelor|bsc|b\.tech|degree", req, re.I) else 2
        if found == "None":
            score = 20.0
            note = "Required education could not be verified from the resume — flagged for review rather than assumed."
        else:
            diff = DEGREE_RANK[found] - target_rank
            score = {2: 100.0, 1: 85.0, 0: 100.0, -1: 45.0}.get(diff if diff <= 1 else 0,
                                                              100.0 if diff >= 0 else 45.0)
            if diff >= 1:
                score = 100.0
            note = ""
    return {"score": round(score, 1), "found": found, "required": req or "None stated",
            "notes": ([note] if note else [])}


def score_projects(job, feats) -> dict:
    projects = feats.get("projects", [])
    if not projects:
        return {"score": 25.0, "relevant": [],
                "notes": ["No projects section found — project relevance could not be assessed."]}
    text = feats.get("text", "").lower()
    terms = set()
    for s in (job.required_skills or []) + (job.preferred_skills or []):
        terms.update(t.strip().lower() for t in re.split(r"[/,]", s) if len(t.strip()) > 2)
    terms.update(t for t in _norm(job.description).split() if len(t) > 4)
    relevant, detail = [], []
    for p in projects:
        blob = (p.get("name", "") + " " + p.get("detail", "")).lower()
        hits = sorted({t for t in terms if t and t in blob})
        if hits:
            relevant.append(p)
            detail.append({"project": p.get("name", ""), "matched": hits[:6]})
    base = 40.0 + 60.0 * min(1.0, len(relevant) / max(1, len(projects)))
    return {"score": round(base, 1), "relevant": relevant[:5], "detail": detail[:5], "notes": []}


def score_keywords(job, feats) -> dict:
    text = feats.get("text", "").lower()
    kws = [k.strip() for k in (job.keywords or []) if k.strip()]
    if not kws:
        # derive from description: frequent meaningful words
        words = [w for w in _norm(job.description).split() if len(w) > 4]
        freq = {}
        for w in words:
            freq[w] = freq.get(w, 0) + 1
        kws = [w for w, _ in sorted(freq.items(), key=lambda x: -x[1])[:15]]
    if not kws:
        return {"score": 50.0, "coverage": [], "notes": ["Job description too short to derive keywords."]}
    coverage = [(k, text.count(k.lower())) for k in kws]
    present = sum(1 for _, c in coverage if c > 0)
    return {"score": round(100.0 * present / len(kws), 1),
            "coverage": [k for k, c in coverage if c > 0][:15], "notes": []}


def screen_candidate(job, feats: dict, weights: dict | None = None) -> dict:
    """feats = whitelist dict: skills, education, experience, projects, job_titles,
    total_years_experience, text. NO name/contact/protected fields are accepted."""
    w = normalize_weights(weights or DEFAULT_WEIGHTS)
    s = score_skills(job, feats)
    e = score_experience(job, feats)
    d = score_education(job, feats)
    p = score_projects(job, feats)
    k = score_keywords(job, feats)

    overall = (w["skills"] * s["score"] + w["experience"] * e["score"] +
               w["education"] * d["score"] + w["projects"] * p["score"] +
               w["keywords"] * k["score"]) / 100.0

    strengths, areas = [], []
    if s["score"] >= 70:
        strengths.append(f"Strong skills alignment ({s['skills_match_pct']:.0f}% of required/preferred skills matched).")
    if s["matched"]:
        strengths.append("Matched skills: " + ", ".join(s["matched"][:10]) + ".")
    if e["score"] >= 70:
        strengths.append(f"Experience exceeds the requirement ({e['years']:.1f} yrs vs {e['min_years']:.0f} required).")
    if d["score"] >= 85 and d["found"] != "None":
        strengths.append(f"Education meets the requirement ({d['found']}).")
    if p["score"] >= 60 and p.get("relevant"):
        strengths.append(f"{len(p['relevant'])} project(s) relevant to this role.")
    if k["score"] >= 70:
        strengths.append("Resume covers most job-specific keywords.")

    if s["missing"]:
        areas.append("Missing required skills: " + ", ".join(s["missing"][:10]) + ".")
    if e["score"] < 70 and e["min_years"] > 0:
        areas.append(f"Experience ({e['years']:.1f} yrs) is below the required {e['min_years']:.0f} yrs.")
    if d["score"] < 70:
        areas.append("Education requirement not clearly met or verified — review manually.")
    if p["score"] < 40:
        areas.append("Few or no projects clearly related to this role.")
    if k["score"] < 50:
        areas.append("Resume mentions few of the job's specific keywords/domain terms.")

    needs_review = []
    for n in s["notes"] + e["notes"] + d["notes"] + p["notes"] + k["notes"]:
        needs_review.append(n)
    if feats.get("total_years_experience", 0) <= 0:
        needs_review.append("Experience dates missing or unparsable — years of experience could not be verified.")

    return {
        "overall_score": round(overall, 1),
        "skills_score": s["score"], "experience_score": e["score"],
        "education_score": d["score"], "projects_score": p["score"],
        "keywords_score": k["score"], "skills_match_pct": s["skills_match_pct"],
        "weights_used": w, "matched_skills": s["matched"], "missing_skills": s["missing"],
        "strengths": strengths[:8], "areas_for_review": areas[:8],
        "needs_review": needs_review,
        "experience_years": e["years"], "education_found": d["found"],
        "relevant_projects": p.get("detail", []),
    }
