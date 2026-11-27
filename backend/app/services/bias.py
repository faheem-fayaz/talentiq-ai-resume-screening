"""Rule-based bias detection for job descriptions and screening consistency.

IMPORTANT LIMITATION (communicated in-product): this is a lexicon/rule
based analyzer. It catches common biased wordings; it does NOT guarantee
the system or its outputs are bias-free, and a clean report is not proof
of absence of bias.
"""
import re
from datetime import datetime

# (regex, category, explanation, neutral suggestion)
LEXICON = [
    (r"\byoung(?:\s+and\s+\w+)?\b", "age",
     "References to being 'young' can proxy for age and may discriminate against older applicants.",
     "Describe the energy or pace of the role instead, e.g. 'fast-paced environment'."),
    (r"\benergetic\b", "age",
     "'Energetic' is often read as an age proxy, implicitly favoring younger candidates.",
     "Focus on outcomes, e.g. 'ability to manage a high-volume workload'."),
    (r"\bdigital native\b", "age",
     "'Digital native' implies a generational (age) profile.",
     "State the concrete skills needed, e.g. 'experience with modern web tooling'."),
    (r"\brecent graduate\b(?!.*optional)", "age",
     "Requiring recent graduates can exclude qualified candidates by age.",
     "Ask for the relevant skills or degree instead of graduation recency."),
    (r"\b(sales|business)?man\b(?!\w)", "gender",
     "Gendered job titles (e.g. 'salesman') exclude non-male applicants.",
     "Use a neutral title, e.g. 'sales representative' or 'account executive'."),
    (r"\bhe/she\b|\bhim/her\b", "gender",
     "Binary pronoun pairs assume a gender binary; neutral phrasing is more inclusive.",
     "Use 'they/their' or address the candidate directly ('you will...')."),
    (r"\baggressive\b", "gender",
     "'Aggressive' is stereotypically masculine-coded and can discourage many applicants.",
     "Use 'assertive', 'competitive drive', or describe the target behavior."),
    (r"\bdominant\b|\balpha\b", "gender",
     "Dominance-coded language tends to be masculine-coded.",
     "Describe collaboration or leadership outcomes instead."),
    (r"\bnative english (speaker|proficiency)\b", "cultural",
     "'Native English speaker' can discriminate by national origin rather than measure language ability.",
     "Ask for 'professional working proficiency in English' or a stated language level."),
    (r"\bperfect(ly)? (spoken|written) english\b", "cultural",
     "Absolute language requirements can proxy for national origin.",
     "State the functional language level the role actually requires."),
    (r"\bmature (candidate|applicant|person)?\b", "age",
     "'Mature' references age directly or indirectly.",
     "Describe the experience depth required, e.g. '5+ years of relevant experience'."),
    (r"\b(|overly\s)qualified\b", "other",
     "Screening out 'overqualified' candidates can constitute age discrimination.",
     "Set the genuine requirements of the role without upper bounds."),
    (r"\bable[- ]bodied\b", "disability",
     "'Able-bodied' excludes disabled candidates and is rarely job-related.",
     "Describe the actual physical tasks, if any, e.g. 'ability to lift 15 kg occasionally'."),
    (r"\bno disabilities\b|\bhealthy\b|\bfit\b(?!ted)", "disability",
     "Health/fitness wording can discriminate against disabled candidates.",
     "Only list genuine, job-related physical requirements in functional terms."),
    (r"\bmust be willing to (work )?(long )?(weekend|night|overtime)s?\b(?!.*reasonable)",
     "other",
     "Blanket overtime demands without qualification may disadvantage caregivers (often women) and disabled candidates.",
     "State actual schedule expectations and note accommodations are available."),
    (r"\b(married|single|family (plans|status)|children|kids)\b", "other",
     "Marital/family status is a protected characteristic in many jurisdictions and is never job-related.",
     "Remove all personal/family-status references."),
    (r"\b(religion|religious|church|mosque)\b", "cultural",
     "Religious references are protected characteristics and should not appear in requirements.",
     "Remove religious references; if schedule flexibility is the concern, describe it functionally."),
    (r"\bphotograph required\b|\binclude (a )?(photo|photograph)\b", "other",
     "Requiring photographs invites appearance-, gender-, age-, and race-based bias.",
     "Do not request photos with applications."),
    (r"\b(non[- ])?smoker\b", "other",
     "Lifestyle requirements like 'non-smoker' are generally unrelated to job performance.",
     "Reference workplace policy compliance instead of personal habits."),
]

MIN_EXPERIENCE_JUSTIFY_WORDS = ["complex", "lead", "senior", "architect", "mentor",
                                "strategic", "ownership", "scale", "production"]


def analyze_job_description(job) -> list:
    """Return a list of warning dicts for the job description text + requirements."""
    text = (job.description or "") + "\n" + (job.title or "") + " " + (job.required_education or "")
    warnings = []
    seen = set()
    for pat, cat, expl, suggestion in LEXICON:
        m = re.search(pat, text, re.IGNORECASE)
        if not m:
            continue
        phrase = m.group(0).strip()
        key = (cat, phrase.lower())
        if key in seen:
            continue
        seen.add(key)
        warnings.append({
            "matched_text": phrase,
            "risk_category": cat,
            "explanation": f"Found '{phrase}' in the job posting. {expl}",
            "suggestion": suggestion,
            "source": "job_description",
        })

    # job-unrelated / disproportionate requirements
    min_years = job.min_years_experience or 0
    if min_years >= 10:
        warnings.append({
            "matched_text": f"{min_years}+ years experience required",
            "risk_category": "other",
            "explanation": ("Very high experience minimums (10+ years) can disproportionately exclude "
                            "qualified candidates and are rarely justified unless the role genuinely "
                            "requires deep, accumulated expertise."),
            "suggestion": "Lower the minimum to what the role demonstrably needs, or split into preferred.",
            "source": "job_description",
        })
    if min_years >= 5 and not any(w in (job.description or "").lower()
                                  for w in MIN_EXPERIENCE_JUSTIFY_WORDS):
        warnings.append({
            "matched_text": f"{min_years}+ years experience required",
            "risk_category": "data",
            "explanation": ("The description does not explain why this experience level is needed — "
                            "seniority requirements without justification can filter out capable "
                            "candidates unnecessarily."),
            "suggestion": "Add the scope/complexity that justifies the requirement, or reduce it.",
            "source": "job_description",
        })
    req_edu = (job.required_education or "").lower()
    if re.search(r"master|phd|doctorate", req_edu) and not re.search(
            r"research|academ|scientist|specialist", (job.description or ""), re.IGNORECASE):
        warnings.append({
            "matched_text": job.required_education,
            "risk_category": "data",
            "explanation": ("An advanced degree is required, but the description does not indicate "
                            "research/academic work. Degree inflation excludes experienced candidates "
                            "who learned equivalent skills in practice."),
            "suggestion": "Consider 'Bachelor's degree or equivalent practical experience'.",
            "source": "job_description",
        })
    if not (job.required_skills or []):
        warnings.append({
            "matched_text": "No required skills defined",
            "risk_category": "data",
            "explanation": ("No required skills are defined for this job, so candidate comparisons will "
                            "rely heavily on keyword and experience matching — screening may be less "
                            "fair and less accurate."),
            "suggestion": "Define the concrete required skills before screening.",
            "source": "screening",
        })
    return warnings


def candidate_consistency_flags(candidate, screening) -> list:
    """Missing/inconsistent information flags for a screened candidate (never assumptions)."""
    flags = []
    if (candidate.email or "").strip() == "":
        flags.append("No email address was found in the resume.")
    if not candidate.education:
        flags.append("No education entries parsed — education requirement could not be verified.")
    if not candidate.experience:
        flags.append("No work experience entries parsed — experience score is conservative.")
    if screening and (screening.needs_review or []):
        flags.extend(screening.needs_review)
    return flags
