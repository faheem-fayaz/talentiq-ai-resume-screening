import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { Loading, ErrorState, EmptyState, StatusBadge } from "../components/ui/bits";
import { useToast } from "../components/ui/toast-context";

const CATEGORY_COLORS = {
  age: "badge-amber", gender: "badge-indigo", disability: "badge-blue",
  cultural: "badge-green", other: "badge-gray", data: "badge-red",
};

export default function BiasAnalysis() {
  const [jobs, setJobs] = useState([]);
  const [jobId, setJobId] = useState("");
  const [warnings, setWarnings] = useState(null);
  const [limitations, setLimitations] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const toast = useToast();

  useEffect(() => {
    api.get("/api/jobs").then((js) => {
      setJobs(js);
      if (js.length) setJobId(String(js[0].id));
    }).catch((e) => setError(e.message));
    api.get("/api/bias/limitations").then((r) => setLimitations(r.text)).catch(() => {});
  }, []);

  const load = (id) => {
    if (!id) { setWarnings([]); return; }
    api.get(`/api/bias?job_id=${id}`).then(setWarnings).catch((e) => setError(e.message));
  };
  useEffect(() => {
    let cancelled = false;
    if (!jobId) return;
    api.get(`/api/bias?job_id=${jobId}`)
      .then((w) => { if (!cancelled) setWarnings(w); })
      .catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [jobId]);

  const runAnalysis = async () => {
    if (!jobId) return;
    setRunning(true);
    try {
      const res = await api.post(`/api/jobs/${jobId}/bias-analysis`);
      toast(`Analysis complete — ${res.created} warning(s) found`, res.created ? "info" : "success");
      load(jobId);
    } catch (e) { toast(e.message, "error"); }
    setRunning(false);
  };

  const setStatus = async (id, status) => {
    try {
      await api.patch(`/api/bias/${id}/status`, { status });
      setWarnings((ws) => ws.map((w) => (w.id === id ? { ...w, status } : w)));
    } catch (e) { toast(e.message, "error"); }
  };

  if (error) return <ErrorState message={error} />;

  const job = jobs.find((j) => String(j.id) === jobId);
  const filtered = (warnings || []).filter((w) => w.source === "job_description");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Bias Analysis</h1>
        <p className="text-sm text-slate-500">
          Detect potentially discriminatory wording in job descriptions and missing-data flags
        </p>
      </div>

      {/* honest limitations notice — required */}
      <div className="rounded-xl bg-amber-50 border border-amber-300 px-5 py-4 text-sm text-amber-900">
        <b>⚠ Important limitations.</b> {limitations ||
          "This analyzer is rule-based; it does not guarantee bias-free screening."}{" "}
        Protected characteristics (name, gender, age, religion, ethnicity, disability, photographs)
        are structurally excluded from candidate scoring — the scoring engine only receives skills,
        experience, education, projects, and keyword text.
      </div>

      <div className="card p-5 space-y-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="min-w-[240px]">
            <label className="label">Job opening</label>
            <select className="input" value={jobId} onChange={(e) => setJobId(e.target.value)}>
              {jobs.length === 0 && <option value="">No jobs yet</option>}
              {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
            </select>
          </div>
          <button className="btn-primary" onClick={runAnalysis} disabled={!jobId || running}>
            {running ? "Analyzing…" : "Run bias analysis"}
          </button>
          {job?.bias_analyzed_at && (
            <span className="text-xs text-slate-400">
              Last analyzed {new Date(job.bias_analyzed_at).toLocaleString()}
            </span>
          )}
        </div>

        {!jobId || jobs.length === 0 ? (
          <EmptyState icon="🛡" title="No job openings to analyze"
            hint="Create a job opening first, then run bias analysis on its description." />
        ) : warnings === null ? (
          <Loading />
        ) : filtered.length === 0 ? (
          <EmptyState icon="✅" title="No bias warnings for this job"
            hint="Run analysis to re-check the description. Remember: a clean report does not prove the absence of bias." />
        ) : (
          <ul className="space-y-3">
            {filtered.map((w) => (
              <li key={w.id} className="border border-slate-200 rounded-lg p-4">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className={`${CATEGORY_COLORS[w.risk_category] || "badge-gray"} capitalize`}>
                    {w.risk_category} risk
                  </span>
                  <code className="text-sm bg-red-50 text-red-700 rounded px-2 py-0.5">
                    "{w.matched_text}"
                  </code>
                  <span className="ml-auto"><StatusBadge status={w.status} /></span>
                </div>
                <p className="text-sm text-slate-600 mt-2">{w.explanation}</p>
                <p className="text-sm text-emerald-700 mt-1">
                  <b>Suggested neutral wording:</b> {w.suggestion}
                </p>
                <div className="flex gap-2 mt-3">
                  <button className="btn-secondary !py-1" onClick={() => setStatus(w.id, "reviewed")}>
                    Mark reviewed
                  </button>
                  <button className="btn-secondary !py-1" onClick={() => setStatus(w.id, "dismissed")}>
                    Dismiss
                  </button>
                  <button className="btn-secondary !py-1" onClick={() => setStatus(w.id, "pending")}>
                    Re-open
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
