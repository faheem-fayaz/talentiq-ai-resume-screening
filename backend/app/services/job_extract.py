"""Rule-based requirement extraction from pasted job description text.

Suggestions only — the recruiter reviews and edits before saving.
"""
import re

from .parser import SKILL_DICTIONARY
from .scoring import DEGREE_RANK

CUE_REQUIRED = r"(must have|required|minimum|at least|proficiency in|solid (?:knowledge|experience)|strong (?:knowledge|experience|skills? in)|experience (?:with|in|using))"
CUE_PREFERRED = r"(nice to have|preferred|plus|desirable|bonus|familiarity with|a plus)"

EDU_HINTS = [
    (r"ph\.?d|doctorate", "PhD"),
    (r"master'?s|msc|mba", "Master's degree"),
    (r"bachelor'?s|bsc|b\.?tech|b\.?eng", "Bachelor's degree"),
    (r"associate'?s|diploma", "Associate degree / Diploma"),
]

STOP_EDU_CONTEXT = {"preferred": True}


def extract_requirements(description: str, title: str = "") -> dict:
    text = description or ""
    lower = text.lower()

    # --- skills near required/preferred cues ---
    required, preferred = [], []
    for sentence in re.split(r"(?<=[.;\n])\s+", text):
        s = sentence.strip()
        sl = s.lower()
        if not s or len(s) > 400:
            continue
        for skill in SKILL_DICTIONARY:
            pat = re.escape(skill).replace(r"\ ", r"[\s./-]?")
            m = re.search(r"(?<![a-z0-9+#])" + pat + r"(?![a-z0-9+#])", sl)
            if not m:
                continue
            window = sl[max(0, m.start() - 80):m.end() + 20]
            if re.search(CUE_PREFERRED, window):
                target = preferred
            elif re.search(CUE_REQUIRED, window):
                target = required
            else:
                target = None
            if target is not None and skill not in required and skill not in preferred:
                target.append(skill)

    # fallback: if nothing cued, list the most mentioned skills as required suggestions
    if not required and not preferred:
        freq = []
        for skill in SKILL_DICTIONARY:
            pat = re.escape(skill).replace(r"\ ", r"[\s./-]?")
            n = len(re.findall(r"(?<![a-z0-9+#])" + pat + r"(?![a-z0-9+#])", lower))
            if n:
                freq.append((n, skill))
        required = [s for _, s in sorted(freq, reverse=True)[:8]]

    # --- experience ---
    min_years = 0
    m = re.search(r"(\d{1,2})\s*\+?\s*(?:-|\s)?\s*years?(?:\s+of)?(?:\s+\w+){0,3}\s+experience", lower)
    if not m:
        m = re.search(r"experience\s*[:\-]?\s*(\d{1,2})\s*\+?\s*years?", lower)
    if m:
        min_years = int(m.group(1))

    # --- education ---
    education = ""
    for pat, lvl in EDU_HINTS:
        if re.search(pat, lower):
            education = lvl
            # keep highest level mentioned if it's "required"-adjacent, prefer strongest mentioned
            break
    if re.search(r"degree (?:in|or equivalent)", lower) and not education:
        education = "Bachelor's degree"
    if re.search(r"or equivalent (?:practical|work) experience", lower):
        education += " (or equivalent practical experience)" if education else "Or equivalent practical experience"

    # --- keywords: most frequent meaningful words ---
    words = re.findall(r"[a-zA-Z][a-zA-Z+#.-]{3,}", lower)
    stop = {"with", "that", "this", "from", "your", "have", "will", "team", "work",
            "role", "you", "our", "their", "about", "they", "them", "who", "what",
            "when", "years", "experience", "using", "into", "such", "other", "more",
            "than", "also", "must", "should", "including", "well", "make", "help",
            "strong", "good", "great", "job", "apply", "please", "candidate",
            "candidates", "company", "position", "able", "across", "within"}
    freq = {}
    for w in words:
        if w not in stop:
            freq[w] = freq.get(w, 0) + 1
    keywords = [w for w, n in sorted(freq.items(), key=lambda x: (-x[1], x[0]))[:15] if n >= 2]

    return {
        "required_skills": required[:12],
        "preferred_skills": preferred[:10],
        "min_years_experience": min_years,
        "required_education": education,
        "keywords": keywords,
    }
