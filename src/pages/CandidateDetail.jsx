import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, resumeUrl, downloadFile } from "../lib/api";
import {
  Loading, ErrorState, ScoreBadge, StatusBadge, ScoreRing,
  ConfirmDialog,
} from "../components/ui/bits";
import { useToast } from "../components/ui/toast-context";

export default function CandidateDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [c, setC] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [note, setNote] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [decisionReason, setDecisionReason] = useState("");
  const toast = useToast();

  const load = () => {
    setLoading(true);
    api.get(`/api/candidates/${id}`)
      .then(setC)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(() => {
    let cancelled = false;
    api.get(`/api/candidates/${id}`)
      .then((c) => { if (!cancelled) setC(c); })
      .catch((e) => { if (!cancelled) setError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [id]);

  if (loading) return <Loading label="Loading candidate…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!c) return null;

  const decide = async (decision) => {
    try {
      await api.post(`/api/candidates/${id}/decision`, { decision, reason: decisionReason });
      toast(decision === "shortlisted" ? "Candidate shortlisted" : decision === "rejected" ? "Candidate rejected" : "Status reset", "success");
      setDecisionReason("");
      load();
    } catch (e) { toast(e.message, "error"); }
  };

  const addNote = async (e) => {
    e.preventDefault();
    if (!note.trim()) return;
    try {
      await api.post(`/api/candidates/${id}/notes`, { body: note.trim() });
      setNote("");
      toast("Note added", "success");
      load();
    } catch (e) { toast(e.message, "error"); }
  };

  const s = c.latest_screening;
  const screen = c.latest_screening ? c.latest_screening : null;

  return (
    <div className="space-y-6">
      <button className="text-sm text-slate-500 hover:text-slate-800" onClick={() => navigate(-1)}>
        ← Back
      </button>

      {/* header card */}
      <div className="card p-6 flex flex-col sm:flex-row gap-6">
        <ScoreRing value={s?.overall_score} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-3 flex-wrap">
            <h1 className="text-2xl font-bold text-slate-800">{c.name}</h1>
            <StatusBadge status={c.screening_status} />
          </div>
          <p className="text-sm text-slate-500 mt-1">
            {c.email || "No email found"} · {c.phone || "No phone found"} ·{" "}
            {c.total_years_experience} yrs experience
          </p>
          <p className="text-sm text-slate-500">
            Position: <b>{c.job_title || "unassigned"}</b> · Uploaded{" "}
            {new Date(c.upload_date).toLocaleDateString()} · Resume: {c.resume_original_name || "—"}
          </p>
          <div className="flex flex-wrap gap-2 mt-4">
            <a className="btn-secondary" href={resumeUrl(c.id)} target="_blank" rel="noopener noreferrer">
              📄 View original resume
            </a>
            <button className="btn-secondary" onClick={() => downloadFile(`/api/analytics/candidates/${c.id}/report.csv`)}>
              ⬇ Export screening report
            </button>
            {c.job && (
              <button className="btn-success" onClick={() => decide("shortlisted")}>Shortlist</button>
            )}
            <button className="btn-danger" onClick={() => decide("rejected")}>Reject</button>
            <button className="btn-secondary" onClick={() => setConfirmDelete(true)}>Delete</button>
          </div>
          {(decide !== null) && (
            <input className="input mt-3 max-w-md" placeholder="Optional decision reason (recorded in history)"
              value={decisionReason} onChange={(e) => setDecisionReason(e.target.value)} />
          )}
        </div>
      </div>

      {/* parse honesty warnings */}
      {(c.parse_warnings || []).length > 0 && (
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-800">
          <b>Parsing notes (fields left unknown, not invented):</b>
          <ul className="mt-1 list-disc list-inside">
            {c.parse_warnings.map((w, i) => <li key={i}>{w}</li>)}
          </ul>
        </div>
      )}

      <div className="grid lg:grid-cols-3 gap-6">
        {/* left: parsed resume */}
        <div className="lg:col-span-2 space-y-6">
          <Card title="Skills">
            <div className="flex flex-wrap gap-1">
              {(c.skills || []).map((sk) => <span key={sk} className="badge-indigo">{sk}</span>)}
              {(c.skills || []).length === 0 && <span className="text-sm text-slate-400">None detected</span>}
            </div>
          </Card>

          <Card title="Work experience">
            {(c.experience || []).length === 0 ? (
              <span className="text-sm text-slate-400">No work experience entries detected</span>
            ) : (
              <ul className="space-y-3">
                {c.experience.map((e, i) => (
                  <li key={i} className="border-l-2 border-indigo-200 pl-3">
                    <div className="font-medium text-slate-700 text-sm">
                      {e.title || "Unknown title"}
                      {e.company && <span className="text-slate-500"> · {e.company}</span>}
                    </div>
                    <div className="text-xs text-slate-400">
                      {e.dates} · {Math.round(e.duration_months / 12 * 10) / 10} yrs
                    </div>
                    {(e.highlights || []).length > 0 && (
                      <ul className="text-xs text-slate-500 mt-1 list-disc list-inside">
                        {e.highlights.map((h, j) => <li key={j}>{h}</li>)}
                      </ul>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Education">
            {(c.education || []).length === 0 ? (
              <span className="text-sm text-slate-400">No education entries detected</span>
            ) : (
              <ul className="space-y-2">
                {c.education.map((e, i) => (
                  <li key={i} className="text-sm text-slate-600">
                    {e.degree && <span className="badge-blue mr-2">{e.degree}</span>}
                    {e.institution}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Projects">
            {(c.projects || []).length === 0 ? (
              <span className="text-sm text-slate-400">No projects detected</span>
            ) : (
              <ul className="space-y-2">
                {c.projects.map((p, i) => (
                  <li key={i} className="text-sm text-slate-600">
                    <b>{p.name}</b>{p.detail && <span> — {p.detail}</span>}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Certifications">
            {(c.certifications || []).length === 0 ? (
              <span className="text-sm text-slate-400">None detected</span>
            ) : (
              <ul className="list-disc list-inside text-sm text-slate-600">
                {c.certifications.map((cert, i) => <li key={i}>{cert}</li>)}
              </ul>
            )}
          </Card>

          {/* match breakdown */}
          {s && (
            <Card title={`Match breakdown — ${screen.weights_used ? "weights: " + Object.entries(screen.weights_used).map(([k, v]) => `${k} ${Math.round(v)}%`).join(", ") : ""}`}>
              <BreakdownRow label="Overall match" value={s.overall_score} />
              <BreakdownRow label="Skills match" value={s.skills_score} suffix={` (${Math.round(s.skills_match_pct)}% skills matched)`} />
              <BreakdownRow label="Experience" value={s.experience_score} />
              <BreakdownRow label="Education" value={s.education_score} />
              <BreakdownRow label="Project relevance" value={s.projects_score} />
              <BreakdownRow label="Job keywords" value={s.keywords_score} />
              <div className="grid sm:grid-cols-2 gap-4 mt-4">
                <div>
                  <h4 className="text-xs font-semibold text-emerald-700 uppercase mb-1">Matched skills</h4>
                  <div className="flex flex-wrap gap-1">
                    {(s.matched_skills || []).map((m) => <span key={m} className="badge-green">{m}</span>)}
                    {(s.matched_skills || []).length === 0 && <span className="text-xs text-slate-400">None</span>}
                  </div>
                </div>
                <div>
                  <h4 className="text-xs font-semibold text-red-700 uppercase mb-1">Missing required skills</h4>
                  <div className="flex flex-wrap gap-1">
                    {(s.missing_skills || []).map((m) => <span key={m} className="badge-red">{m}</span>)}
                    {(s.missing_skills || []).length === 0 && <span className="text-xs text-slate-400">None</span>}
                  </div>
                </div>
              </div>
              {s.strengths?.length > 0 && (
                <>
                  <h4 className="text-xs font-semibold text-slate-600 uppercase mt-4 mb-1">Strengths</h4>
                  <ul className="text-sm text-slate-600 list-disc list-inside">
                    {s.strengths.map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </>
              )}
              {s.areas_for_review?.length > 0 && (
                <>
                  <h4 className="text-xs font-semibold text-slate-600 uppercase mt-3 mb-1">Areas requiring further evaluation</h4>
                  <ul className="text-sm text-slate-600 list-disc list-inside">
                    {s.areas_for_review.map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </>
              )}
            </Card>
          )}
        </div>

        {/* right: bias info, notes, history */}
        <div className="space-y-6">
          <Card title="Bias review">
            {(c.bias_flags || []).length === 0 ? (
              <p className="text-sm text-slate-500">
                No missing/inconsistent data flags for this candidate's latest screening.
              </p>
            ) : (
              <ul className="text-sm text-amber-700 space-y-1.5">
                {c.bias_flags.map((f, i) => <li key={i}>⚠ {f}</li>)}
              </ul>
            )}
            <p className="text-xs text-slate-400 mt-3">
              Scoring uses only skills, experience, education, projects, and keywords — name and
              protected characteristics are structurally excluded. The system is not guaranteed bias-free.
            </p>
          </Card>

          <Card title="Recruiter notes">
            <form onSubmit={addNote} className="flex gap-2 mb-3">
              <input className="input" placeholder="Add a note…" value={note}
                onChange={(e) => setNote(e.target.value)} />
              <button className="btn-primary shrink-0">Add</button>
            </form>
            {(c.notes || []).length === 0 ? (
              <p className="text-sm text-slate-400">No notes yet.</p>
            ) : (
              <ul className="space-y-2">
                {c.notes.map((n) => (
                  <li key={n.id} className="bg-slate-50 rounded-lg px-3 py-2 text-sm">
                    <div className="text-slate-600">{n.body}</div>
                    <div className="text-xs text-slate-400 mt-0.5">
                      {n.author} · {new Date(n.created_at).toLocaleString()}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Screening history">
            {(c.events || []).length === 0 ? (
              <p className="text-sm text-slate-400">No history yet.</p>
            ) : (
              <ul className="space-y-2.5">
                {c.events.map((e) => (
                  <li key={e.id} className="text-sm border-l-2 border-slate-200 pl-3">
                    <div className="flex items-center gap-2">
                      <span className="badge-gray">{e.event_type}</span>
                      <span className="text-xs text-slate-400">
                        {new Date(e.created_at).toLocaleString()}
                      </span>
                    </div>
                    <div className="text-slate-600 mt-0.5">{e.detail}</div>
                    <div className="text-xs text-slate-400">by {e.actor}</div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title="Delete this candidate?"
        message={`${c.name} and their uploaded resume will be permanently removed. This cannot be undone.`}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={async () => {
          try {
            await api.delete(`/api/candidates/${c.id}`);
            toast("Candidate deleted", "success");
            navigate("/candidates");
          } catch (e) { toast(e.message, "error"); }
          setConfirmDelete(false);
        }}
      />
    </div>
  );
}

function Card({ title, children }) {
  return (
    <div className="card p-5">
      <h2 className="text-sm font-semibold text-slate-700 mb-3">{title}</h2>
      {children}
    </div>
  );
}

function BreakdownRow({ label, value, suffix = "" }) {
  return (
    <div className="flex items-center gap-3 mb-2">
      <span className="text-sm text-slate-600 w-40 shrink-0">{label}</span>
      <div className="flex-1 h-2.5 bg-slate-100 rounded-full overflow-hidden">
        <div className="h-full rounded-full bg-indigo-500 transition-all"
          style={{ width: `${Math.min(100, value ?? 0)}%` }} />
      </div>
      <span className="text-sm font-semibold text-slate-700 w-28 text-right">
        {Math.round(value ?? 0)}{suffix}
      </span>
    </div>
  );
}
