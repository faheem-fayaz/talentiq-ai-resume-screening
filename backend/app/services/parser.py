"""Rule-based resume parsing.

Extracts structured fields from raw resume text using section detection,
regex patterns, and a curated skill dictionary. Every field is honest:
what cannot be found stays empty and is reported in `warnings`.
"""
import re
from datetime import datetime

SECTION_PATTERNS = {
    "education": r"\b(education|academic background|academics|qualifications|educational qualification)\b",
    "experience": r"\b(work experience|professional experience|employment history|experience|career history)\b",
    "skills": r"\b(technical skills|skills|skills & abilities|core competencies|technologies)\b",
    "certifications": r"\b(certifications?|certificates?|licenses?|professional development)\b",
    "projects": r"\b(projects?|personal projects|academic projects|key projects)\b",
}

SKILL_DICTIONARY = sorted({
    # languages
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust", "ruby",
    "php", "swift", "kotlin", "scala", "r", "sql", "html", "css", "bash", "dart",
    # frontend
    "react", "react native", "next.js", "vue.js", "angular", "svelte", "redux",
    "tailwind css", "bootstrap", "jquery", "html5", "css3", "sass", "webpack", "vite",
    # backend / frameworks
    "node.js", "express", "django", "flask", "fastapi", "spring boot", "laravel",
    "asp.net", ".net", "graphql", "rest api", "microservices", "websocket",
    # data / ml
    "machine learning", "deep learning", "nlp", "computer vision", "tensorflow",
    "pytorch", "keras", "scikit-learn", "pandas", "numpy", "spacy", "nltk",
    "hugging face", "opencv", "xgboost", "data analysis", "data visualization",
    "tableau", "power bi", "spark", "hadoop", "kafka", "airflow", "etl",
    # db
    "mysql", "postgresql", "mongodb", "redis", "sqlite", "elasticsearch",
    "dynamodb", "oracle", "sql server",
    # cloud / devops
    "aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "terraform",
    "jenkins", "ci/cd", "git", "github actions", "linux", "nginx", "ansible",
    "prometheus", "grafana", "rabbitmq", "sqs",
    # practices / soft
    "agile", "scrum", "kanban", "tdd", "unit testing", "system design",
    "project management", "team leadership", "communication", "problem solving",
}, key=lambda s: -len(s))

DEGREE_PATTERNS = [
    (r"\bph\.?d\b|\bdoctorate\b|\bdoctoral\b", "PhD"),
    (r"\bm\.?s\.?c\b|\bmaster'?s?(?:\s+of)?\b|\bm\.?eng\b|\bmba\b|\bm\.?s\b|\bpost[- ]?graduate\b", "Master's degree"),
    (r"\bb\.?s\.?c\b|\bbachelor'?s?(?:\s+of)?\b|\bb\.?eng\b|\bb\.?tech\b|\bb\.?a\b|\bb\.?s\b|\bundergraduate\b", "Bachelor's degree"),
    (r"\bassociate'?s? degree\b|\bdiploma\b", "Associate degree / Diploma"),
]
DEGREE_RANK = {"None": 0, "Associate degree / Diploma": 1, "Bachelor's degree": 2,
               "Master's degree": 3, "PhD": 4}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{2,4}\)?[\s.-]?)?\d{3,4}[\s.-]?\d{3,4}")
DATE_RANGE_RE = re.compile(
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4})"
    r"\s*(?:-|–|—|to|until)\s*"
    r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4}|present|current|now)",
    re.IGNORECASE)
MONTHS = {m.lower(): i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}

STOP_NAME_TOKENS = {"curriculum", "vitae", "resume", "profile", "summary", "engineer",
                    "developer", "manager", "analyst", "contact", "phone", "email",
                    "address", "portfolio", "linkedin", "github"}


def _match_month(tok: str):
    tok_l = tok.lower().strip()
    if tok_l in ("present", "current", "now"):
        now = datetime.now()
        return now.month, now.year
    m = re.match(r"([a-z]+)", tok_l)
    if m and m.group(1)[:3] in MONTHS:
        yr = re.search(r"(\d{4})", tok_l)
        if yr:
            return MONTHS[m.group(1)[:3]], int(yr.group(1))
    m = re.match(r"(\d{1,2})/(\d{4})", tok_l)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"(\d{4})$", tok_l)
    if m:
        return 1, int(m.group(1))
    return None


def _months_between(start_tok, end_tok):
    s = _match_month(start_tok)
    e = _match_month(end_tok)
    if not s or not e:
        return None
    sm, sy = s
    em, ey = e
    months = (ey - sy) * 12 + (em - sm)
    return max(months, 0)


def _split_sections(text: str):
    """Return dict section_name -> section text, using line-level headers."""
    lines = text.splitlines()
    sections = {}
    current = "header"
    buf = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            buf.append("")
            continue
        # A header line: short, mostly alphabetic, matches a known section keyword
        if len(stripped) <= 60 and re.fullmatch(
                r"[A-Za-z][A-Za-z &/+'-]{2,60}:?", stripped) and not stripped.endswith("."):
            key = None
            for name, pat in SECTION_PATTERNS.items():
                if re.search(pat, stripped, re.IGNORECASE) and name not in sections:
                    key = name
                    break
            if key:
                sections[current] = "\n".join(buf)
                current = key
                buf = []
                continue
        buf.append(line)
    sections[current] = "\n".join(buf)
    return sections


def extract_name(text: str, sections) -> str:
    header = (sections.get("header") or "").strip()
    for line in header.splitlines():
        cand = line.strip()
        cand = re.sub(r"^(curriculum vitae|resume)[:\s-]*", "", cand, flags=re.IGNORECASE).strip()
        words = cand.split()
        if not words or len(words) > 5 or len(cand) > 48:
            continue
        if EMAIL_RE.search(cand) or any(ch.isdigit() for ch in cand):
            continue
        if any(t in cand.lower() for t in STOP_NAME_TOKENS):
            continue
        if re.fullmatch(r"[A-Za-z][A-Za-z.'-]+(?:\s+[A-Za-z][A-Za-z.'-]+){0,3}", cand):
            return cand
    return ""


def extract_education(sections) -> list:
    body = sections.get("education") or ""
    entries = []
    degree_keys = list(DEGREE_RANK)[1:]
    for line in body.splitlines():
        line = line.strip(" -•*")
        if not line or len(line) < 4:
            continue
        level = None
        for pat, lvl in DEGREE_PATTERNS:
            if re.search(pat, line, re.IGNORECASE):
                level = lvl
                break
        if level or re.search(r"university|college|institute|school|academy", line, re.IGNORECASE):
            entries.append({"degree": level or "", "institution": line, "detail": ""})
    # merge consecutive institution/degree lines into single entries
    merged = []
    for e in entries:
        if merged and (not e["degree"] and merged[-1]["degree"]) or \
           (merged and not merged[-1]["institution"].lower().startswith(("b.", "m.", "ph")) and e["degree"]):
            merged[-1]["institution"] = f'{merged[-1]["institution"]} — {e["institution"]}'
            continue
        merged.append(e)
    return merged[:8] if merged else ([{"degree": "", "institution": body.strip()[:300], "detail": ""}]
                                      if body.strip() else [])


def extract_experience(sections) -> tuple:
    body = sections.get("experience") or ""
    lines = [l for l in body.splitlines()]
    entries = []
    current = None
    for line in lines:
        stripped = line.strip(" -•*")
        if not stripped:
            continue
        m = DATE_RANGE_RE.search(stripped)
        if m and len(stripped) < 160:
            if current:
                entries.append(current)
            start, end = m.group(1), m.group(2)
            title_part = stripped[:m.start()].strip()
            # remove dangling separators/brackets left after date removal
            title_part = re.sub(r"[\s\-–—(|,]+$", "", title_part).strip()
            # common patterns: "Title - Company", "Title at Company", "Title, Company"
            company = ""
            sep = re.match(r"^(.*?)\s+(?:-|–|—|at|@|,)\s+(.*)$", title_part)
            if sep and len(sep.group(2)) <= 60:
                title_part, company = sep.group(1).strip(), sep.group(2).strip()
            current = {"title": title_part or "", "company": company,
                       "dates": f"{start} - {end}",
                       "duration_months": _months_between(start, end) or 0, "highlights": []}
        elif current is not None:
            if not current["company"] and len(stripped) < 80 and not stripped.endswith("."):
                current["company"] = stripped
            elif len(current["highlights"]) < 6:
                current["highlights"].append(stripped[:300])
    if current:
        entries.append(current)

    total = 0.0
    spans = []
    for e in entries:
        dm = DATE_RANGE_RE.search(e.get("dates") or "")
        if dm:
            months = _months_between(dm.group(1), dm.group(2))
            if months is not None:
                e["duration_months"] = months
                spans.append((e["title"], months))
    # merge overlapping periods per title is overkill; sum capped per title-year overlaps
    for _, months in spans:
        total += months
    total_years = round(total / 12.0, 1)
    return entries[:12], total_years


def extract_skills(sections, text: str) -> list:
    body = " ".join([sections.get("skills") or "", text])
    body = body.lower()
    found = []
    for skill in SKILL_DICTIONARY:
        pat = re.escape(skill).replace(r"\ ", r"[\s./-]?")
        if re.search(r"(?<![a-z0-9+#])" + pat + r"(?![a-z0-9+#])", body):
            found.append(skill)
    return found[:60]


def extract_certifications(sections) -> list:
    body = sections.get("certifications") or ""
    out = []
    for line in body.splitlines():
        line = line.strip(" -•*")
        if line and len(line) > 3:
            out.append(line[:200])
    return out[:15]


def extract_projects(sections) -> list:
    body = sections.get("projects") or ""
    out = []
    for line in body.splitlines():
        line = line.strip(" -•*")
        if not line:
            continue
        m = re.match(r"^(.{3,60}?)\s*[:\-–]\s*(.+)$", line)
        if m:
            out.append({"name": m.group(1).strip(), "detail": m.group(2).strip()[:400]})
        elif len(line) > 3:
            out.append({"name": line[:80], "detail": ""})
    return out[:15]


def extract_job_titles(entries) -> list:
    titles = []
    for e in entries:
        t = (e.get("title") or "").strip()
        if t and t.lower() not in {x.lower() for x in titles}:
            titles.append(t)
    return titles


def parse_resume(text: str) -> dict:
    sections = _split_sections(text)
    name = extract_name(text, sections)
    email_m = EMAIL_RE.search(text)
    phone_m = PHONE_RE.search(text.replace("\u00a0", " "))
    phone = ""
    if phone_m:
        digits = re.sub(r"\D", "", phone_m.group(0))
        if 7 <= len(digits) <= 15:
            phone = phone_m.group(0).strip()
    education = extract_education(sections)
    experience, total_years = extract_experience(sections)
    skills = extract_skills(sections, text)
    certifications = extract_certifications(sections)
    projects = extract_projects(sections)
    titles = extract_job_titles(experience)

    warnings = []
    if not name:
        warnings.append("Candidate name could not be identified — shown as Unknown.")
    if not email_m:
        warnings.append("No email address found in the resume.")
    if not phone:
        warnings.append("No phone number found in the resume.")
    if not education or education == [{"degree": "", "institution": "", "detail": ""}]:
        if not (sections.get("education") or "").strip():
            warnings.append("No education section detected — education is unknown.")
    if not (sections.get("experience") or "").strip():
        warnings.append("No work experience section detected — experience is unknown.")
        total_years = 0.0
    if not skills:
        warnings.append("No recognizable skills were detected.")

    return {
        "name": name or "Unknown",
        "email": email_m.group(0) if email_m else "",
        "phone": phone,
        "education": education,
        "experience": experience,
        "skills": skills,
        "certifications": certifications,
        "projects": projects,
        "job_titles": titles,
        "total_years_experience": total_years,
        "warnings": warnings,
    }
