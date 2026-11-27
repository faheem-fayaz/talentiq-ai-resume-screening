import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { Loading, ErrorState, EmptyState, StatusBadge, ConfirmDialog } from "../components/ui/bits";
import { useToast } from "../components/ui/toast-context";

const EMPTY_FORM = {
  title: "", department: "", description: "", required_skills: "",
  preferred_skills: "", min_years_experience: 0, required_education: "",
  keywords: "", status: "open",
};

export default function Jobs() {
  const [jobs, setJobs] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState(null);   // null | "new" | job object
  const [confirmDelete, setConfirmDelete] = useState(null);
  const toast = useToast();

  const load = () => {
    setLoading(true);
    api.get("/api/jobs")
      .then(setJobs)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(() => {
    let cancelled = false;
    api.get("/api/jobs")
      .then((js) => { if (!cancelled) setJobs(js); })
      .catch((e) => { if (!cancelled) setError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  if (loading) return <Loading label="Loading jobs…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Jobs</h1>
          <p className="text-sm text-slate-500">Manage openings and screen candidates against them</p>
        </div>
        <button className="btn-primary" onClick={() => setEditing("new")}>+ New job opening</button>
      </div>

      {jobs.length === 0 ? (
        <div className="card">
          <EmptyState icon="💼" title="No job openings yet"
            hint="Create a job opening with required skills, experience, and education to start screening."
            action={<button className="btn-primary" onClick={() => setEditing("new")}>Create your first job</button>} />
        </div>
      ) : (
        <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-4">
          {jobs.map((j) => (
            <div key={j.id} className="card p-5 flex flex-col gap-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="font-semibold text-slate-800">{j.title}</h3>
                  <p className="text-xs text-slate-500">{j.department || "No department"}</p>
                </div>
                <StatusBadge status={j.status} />
              </div>
              <p className="text-sm text-slate-600 line-clamp-3">{j.description || "No description."}</p>
              <div className="flex flex-wrap gap-1">
                {(j.required_skills || []).slice(0, 5).map((s) => (
                  <span key={s} className="badge-indigo">{s}</span>
                ))}
                {(j.required_skills || []).length > 5 && (
                  <span className="badge-gray">+{(j.required_skills || []).length - 5}</span>
                )}
              </div>
              <div className="text-xs text-slate-500 space-y-0.5">
                <div>Min experience: <b>{j.min_years_experience} yrs</b></div>
                <div>Education: <b>{j.required_education || "None stated"}</b></div>
                <div>Candidates: <b>{j.candidate_count ?? 0}</b></div>
              </div>
              <div className="mt-auto flex gap-2 pt-2 border-t border-slate-100">
                <ScreenButton jobId={j.id} onDone={() => toast("Screening complete", "success")} onError={(m) => toast(m, "error")} />
                <button className="btn-secondary flex-1 justify-center" onClick={() => setEditing(j)}>Edit</button>
                <button className="btn-danger !px-3" title="Delete job" onClick={() => setConfirmDelete(j)}>🗑</button>
              </div>
            </div>
          ))}
        </div>
      )}

      {editing && (
        <JobForm
          job={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(msg) => { setEditing(null); toast(msg, "success"); load(); }}
          onError={(m) => toast(m, "error")}
        />
      )}

      <ConfirmDialog
        open={!!confirmDelete}
        title="Delete job opening?"
        message={`"${confirmDelete?.title}" will be removed. Candidates stay, but their link to this job is removed. This cannot be undone.`}
        onCancel={() => setConfirmDelete(null)}
        onConfirm={async () => {
          try {
            await api.delete(`/api/jobs/${confirmDelete.id}`);
            toast("Job deleted", "success");
            load();
          } catch (e) { toast(e.message, "error"); }
          setConfirmDelete(null);
        }}
      />
    </div>
  );
}

function ScreenButton({ jobId, onDone, onError }) {
  const [busy, setBusy] = useState(false);
  const run = async () => {
    setBusy(true);
    try {
      await api.post("/api/screening/run", { job_id: Number(jobId) });
      onDone();
    } catch (e) { onError(e.message); }
    setBusy(false);
  };
  return (
    <button className="btn-primary flex-1 justify-center" onClick={run} disabled={busy}>
      {busy ? "Screening…" : "Screen candidates"}
    </button>
  );
}

function JobForm({ job, onClose, onSaved, onError }) {
  const isEdit = !!job;
  const [form, setForm] = useState(job ? {
    ...job,
    required_skills: (job.required_skills || []).join(", "),
    preferred_skills: (job.preferred_skills || []).join(", "),
    keywords: (job.keywords || []).join(", "),
  } : EMPTY_FORM);
  const [extracted, setExtracted] = useState(null);
  const [busy, setBusy] = useState(false);
  const [extracting, setExtracting] = useState(false);

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const extract = async () => {
    if (!form.description.trim()) return;
    setExtracting(true);
    try {
      const res = await api.post("/api/jobs/extract-requirements", { description: form.description });
      setExtracted(res);
      setForm((f) => ({
        ...f,
        required_skills: f.required_skills || res.required_skills.join(", "),
        preferred_skills: f.preferred_skills || res.preferred_skills.join(", "),
        min_years_experience: f.min_years_experience || res.min_years_experience,
        required_education: f.required_education || res.required_education,
        keywords: f.keywords || res.keywords.join(", "),
      }));
    } catch (e) { onError(e.message); }
    setExtracting(false);
  };

  const save = async (e) => {
    e.preventDefault();
    setBusy(true);
    const split = (s) => (s || "").split(",").map((x) => x.trim()).filter(Boolean);
    const payload = {
      title: form.title,
      department: form.department,
      description: form.description,
      required_skills: split(form.required_skills),
      preferred_skills: split(form.preferred_skills),
      min_years_experience: Number(form.min_years_experience) || 0,
      required_education: form.required_education,
      keywords: split(form.keywords),
      status: form.status || "open",
    };
    try {
      if (isEdit) await api.put(`/api/jobs/${job.id}`, payload);
      else await api.post("/api/jobs", payload);
      onSaved(isEdit ? "Job updated" : "Job created");
    } catch (err) { onError(err.message); }
    setBusy(false);
  };

  return (
    <div className="fixed inset-0 z-[80] bg-slate-900/50 overflow-y-auto p-4">
      <form onSubmit={save} className="card max-w-3xl mx-auto my-6 p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-800">
            {isEdit ? `Edit — ${job.title}` : "New job opening"}
          </h2>
          <button type="button" className="btn-secondary" onClick={onClose}>Close</button>
        </div>

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Job title *</label>
            <input className="input" required value={form.title} onChange={set("title")}
              placeholder="e.g. Senior Backend Engineer" />
          </div>
          <div>
            <label className="label">Department</label>
            <input className="input" value={form.department} onChange={set("department")}
              placeholder="e.g. Engineering" />
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between">
            <label className="label">Job description</label>
            <button type="button" className="text-xs text-indigo-600 hover:underline"
              onClick={extract} disabled={extracting || !form.description.trim()}>
              {extracting ? "Extracting…" : "✨ Extract requirements from description"}
            </button>
          </div>
          <textarea className="input min-h-[140px]" value={form.description}
            onChange={set("description")}
            placeholder="Paste the full job description here, then extract requirements to pre-fill the fields below." />
          <p className="text-xs text-slate-400 mt-1">
            Extraction is rule-based and only suggests values — review and edit them before saving.
          </p>
        </div>

        {extracted && (
          <div className="rounded-lg bg-indigo-50 border border-indigo-200 px-4 py-3 text-sm text-indigo-800">
            Suggested from description: <b>{extracted.required_skills.join(", ") || "—"}</b> required;
            <b> {extracted.preferred_skills.join(", ") || "—"}</b> preferred;
            <b> {extracted.min_years_experience} yrs</b>;
            <b> {extracted.required_education || "no education requirement found"}</b>. Fields below were pre-filled — edit as needed.
          </div>
        )}

        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Required skills (comma-separated)</label>
            <input className="input" value={form.required_skills} onChange={set("required_skills")}
              placeholder="python, fastapi, postgresql" />
          </div>
          <div>
            <label className="label">Preferred skills (comma-separated)</label>
            <input className="input" value={form.preferred_skills} onChange={set("preferred_skills")}
              placeholder="docker, aws" />
          </div>
          <div>
            <label className="label">Minimum experience (years)</label>
            <input className="input" type="number" min="0" max="30" value={form.min_years_experience}
              onChange={set("min_years_experience")} />
          </div>
          <div>
            <label className="label">Required education</label>
            <input className="input" value={form.required_education} onChange={set("required_education")}
              placeholder="e.g. Bachelor's degree" />
          </div>
          <div>
            <label className="label">Job keywords (comma-separated)</label>
            <input className="input" value={form.keywords} onChange={set("keywords")}
              placeholder="backend, api, microservices" />
          </div>
          <div>
            <label className="label">Status</label>
            <select className="input" value={form.status} onChange={set("status")}>
              <option value="open">Open</option>
              <option value="closed">Closed</option>
            </select>
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy}>
            {busy ? "Saving…" : isEdit ? "Save changes" : "Create job"}
          </button>
        </div>
      </form>
    </div>
  );
}
