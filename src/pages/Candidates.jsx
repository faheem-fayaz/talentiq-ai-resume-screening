import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, downloadFile } from "../lib/api";
import { Loading, ErrorState, EmptyState, ScoreBadge, StatusBadge } from "../components/ui/bits";

export default function Candidates() {
  const [candidates, setCandidates] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({
    job_id: "", status: "", skill: "", min_experience: "", min_score: "", search: "",
  });
  const [compareIds, setCompareIds] = useState([]);

  const load = () => {
    setLoading(true);
    setError("");
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) if (v) qs.set(k, v);
    api.get(`/api/candidates?${qs}`)
      .then(setCandidates)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(() => {
    let cancelled = false;
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(filters)) if (v) qs.set(k, v);
    api.get(`/api/candidates?${qs}`)
      .then((cs) => { if (!cancelled) setCandidates(cs); })
      .catch((e) => { if (!cancelled) setError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [filters]);
  useEffect(() => { api.get("/api/jobs").then(setJobs).catch(() => {}); }, []);

  const setF = (k) => (e) => setFilters((f) => ({ ...f, [k]: e.target.value }));
  const toggleCompare = (id) => {
    setCompareIds((ids) =>
      ids.includes(id) ? ids.filter((x) => x !== id)
        : ids.length >= 3 ? ids : [...ids, id]);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Candidates</h1>
          <p className="text-sm text-slate-500">Review, filter, compare, and decide</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-secondary" onClick={() => downloadFile("/api/analytics/summary.csv")}>
            Export summary
          </button>
          <Link to="/compare" className="btn-primary">
            Compare{compareIds.length ? ` (${compareIds.length})` : ""}
          </Link>
        </div>
      </div>

      <div className="card p-4 grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
        <select className="input" value={filters.job_id} onChange={setF("job_id")}>
          <option value="">All positions</option>
          {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
        </select>
        <select className="input" value={filters.status} onChange={setF("status")}>
          <option value="">All statuses</option>
          <option value="new">New</option>
          <option value="screened">Screened</option>
          <option value="shortlisted">Shortlisted</option>
          <option value="rejected">Rejected</option>
        </select>
        <input className="input" placeholder="Skill contains…" value={filters.skill}
          onChange={setF("skill")} />
        <input className="input" type="number" min="0" placeholder="Min experience (yrs)"
          value={filters.min_experience} onChange={setF("min_experience")} />
        <input className="input" type="number" min="0" max="100" placeholder="Min match score"
          value={filters.min_score} onChange={setF("min_score")} />
        <input className="input" placeholder="Search name/email…" value={filters.search}
          onChange={setF("search")} />
      </div>

      {compareIds.length > 0 && (
        <div className="rounded-lg bg-indigo-50 border border-indigo-200 px-4 py-3 text-sm text-indigo-800 flex items-center gap-3 flex-wrap">
          <span>{compareIds.length} selected for comparison (max 3):</span>
          {compareIds.map((id) => {
            const c = (candidates || []).find((x) => x.id === id);
            return <span key={id} className="badge-indigo">{c?.name || `#${id}`}</span>;
          })}
          <Link to="/compare" state={{ ids: compareIds }} className="btn-primary !py-1 ml-auto">
            Compare now
          </Link>
          <button className="text-indigo-500 hover:underline text-xs"
            onClick={() => setCompareIds([])}>clear</button>
        </div>
      )}

      {loading ? (
        <Loading label="Loading candidates…" />
      ) : error ? (
        <ErrorState message={error} onRetry={load} />
      ) : candidates.length === 0 ? (
        <div className="card">
          <EmptyState icon="👥" title="No candidates found"
            hint="Adjust the filters, or upload resumes to get started."
            action={<Link to="/upload" className="btn-primary">Upload resumes</Link>} />
        </div>
      ) : (
        <div className="card overflow-x-auto">
          <table className="table-base">
            <thead>
              <tr>
                <th></th>
                <th>Candidate</th>
                <th>Position</th>
                <th>Match</th>
                <th>Skills</th>
                <th>Experience</th>
                <th>Status</th>
                <th>Uploaded</th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50">
                  <td>
                    <input type="checkbox" className="h-4 w-4 accent-indigo-600"
                      checked={compareIds.includes(c.id)}
                      onChange={() => toggleCompare(c.id)}
                      title="Select for comparison (max 3)" />
                  </td>
                  <td>
                    <Link to={`/candidates/${c.id}`}
                      className="font-medium text-indigo-600 hover:underline">
                      {c.name}
                    </Link>
                    <div className="text-xs text-slate-400">{c.email || "—"}</div>
                  </td>
                  <td>{c.job_title || "—"}</td>
                  <td><ScoreBadge score={c.match_score} /></td>
                  <td>
                    <div className="flex flex-wrap gap-1 max-w-[220px]">
                      {(c.skills || []).slice(0, 4).map((s) => (
                        <span key={s} className="badge-gray">{s}</span>
                      ))}
                      {(c.skills || []).length > 4 && (
                        <span className="badge-gray">+{(c.skills || []).length - 4}</span>
                      )}
                    </div>
                  </td>
                  <td>{c.total_years_experience} yrs</td>
                  <td><StatusBadge status={c.screening_status} /></td>
                  <td className="text-xs text-slate-500">
                    {new Date(c.upload_date).toLocaleDateString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
