import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";
import { api } from "../lib/api";
import { Loading, ErrorState, EmptyState, ScoreBadge, StatusBadge } from "../components/ui/bits";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    api.get("/api/analytics")
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  };
  useEffect(() => {
    let cancelled = false;
    api.get("/api/analytics")
      .then((d) => { if (!cancelled) setData(d); })
      .catch((e) => { if (!cancelled) setError(e.message); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, []);

  if (loading) return <Loading label="Loading dashboard…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const hasData = data.resumes_processed > 0 || data.jobs_total > 0;
  const dist = Object.entries(data.score_distribution || {}).map(([range, count]) => ({ range, count }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Dashboard</h1>
          <p className="text-sm text-slate-500">Recruiting pipeline overview</p>
        </div>
        <Link to="/upload" className="btn-primary">Upload resumes</Link>
      </div>

      {!hasData ? (
        <div className="card">
          <EmptyState
            icon="🚀"
            title="Welcome to TalentIQ"
            hint="Start by creating a job opening, then upload resumes to screen candidates against it."
            action={<Link to="/jobs" className="btn-primary">Create your first job</Link>}
          />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <StatCard label="Candidates screened" value={data.resumes_processed} accent="bg-indigo-500" />
            <StatCard label="Active job openings" value={data.jobs_open} accent="bg-sky-500" />
            <StatCard label="Average match score" value={data.avg_score ?? "—"} accent="bg-emerald-500" />
            <StatCard label="Shortlisted" value={data.shortlisted} accent="bg-amber-500" />
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Score distribution</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={dist}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="range" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Recent screening activity</h2>
              {(data.recent_activity || []).length === 0 ? (
                <EmptyState icon="🕓" title="No activity yet"
                  hint="Screening events will appear here as you upload and screen candidates." />
              ) : (
                <ul className="divide-y divide-slate-100 max-h-64 overflow-auto">
                  {data.recent_activity.map((e, i) => (
                    <li key={i} className="py-2.5 text-sm">
                      <div className="flex items-center gap-2">
                        <span className="badge-indigo">{e.event_type}</span>
                        <span className="text-slate-600 flex-1 min-w-0 truncate">{e.detail}</span>
                      </div>
                      <div className="text-xs text-slate-400 mt-0.5">
                        {e.actor} · {new Date(e.created_at).toLocaleString()}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          <RankedOverview />
        </>
      )}
    </div>
  );
}

function StatCard({ label, value, accent }) {
  return (
    <div className="card p-5 flex items-center gap-4">
      <div className={`h-10 w-1.5 rounded ${accent}`} />
      <div>
        <div className="text-2xl font-bold text-slate-800">{value}</div>
        <div className="text-xs text-slate-500">{label}</div>
      </div>
    </div>
  );
}

function RankedOverview() {
  const [jobs, setJobs] = useState([]);
  const [selected, setSelected] = useState(null);
  const [ranking, setRanking] = useState(null);

  useEffect(() => {
    api.get("/api/jobs").then((js) => {
      setJobs(js);
      if (js.length) setSelected(js[0].id);
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selected) return;
    api.get(`/api/screening/job/${selected}`).then(setRanking).catch(() => setRanking(null));
  }, [selected]);

  return (
    <div className="card p-5">
      <div className="flex items-center justify-between mb-4 gap-2 flex-wrap">
        <h2 className="text-sm font-semibold text-slate-700">Candidate ranking overview</h2>
        <select className="input max-w-xs" value={selected || ""}
          onChange={(e) => setSelected(e.target.value)}>
          {jobs.length === 0 && <option value="">No jobs yet</option>}
          {jobs.map((j) => (
            <option key={j.id} value={j.id}>{j.title}</option>
          ))}
        </select>
      </div>
      {!ranking || ranking.results.length === 0 ? (
        <EmptyState icon="📊" title="No screening results for this job yet"
          hint="Run screening from the Jobs page after uploading resumes." />
      ) : (
        <div className="overflow-x-auto">
          <table className="table-base">
            <thead>
              <tr>
                <th>Rank</th><th>Candidate</th><th>Match</th><th>Skills</th>
                <th>Experience</th><th>Status</th>
              </tr>
            </thead>
            <tbody>
              {ranking.results.slice(0, 8).map((r, i) => (
                <tr key={r.candidate.id} className="hover:bg-slate-50">
                  <td className="font-semibold text-slate-500">#{i + 1}</td>
                  <td>
                    <Link className="text-indigo-600 hover:underline font-medium"
                      to={`/candidates/${r.candidate.id}`}>
                      {r.candidate.name}
                    </Link>
                  </td>
                  <td><ScoreBadge score={r.overall_score} /></td>
                  <td>{Math.round(r.skills_match_pct)}%</td>
                  <td>{r.candidate.total_years_experience} yrs</td>
                  <td><StatusBadge status={r.candidate.screening_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
