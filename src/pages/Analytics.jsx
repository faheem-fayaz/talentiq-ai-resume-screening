import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
  PieChart, Pie, Cell, Legend,
} from "recharts";
import { api, downloadFile } from "../lib/api";
import { Loading, ErrorState, EmptyState } from "../components/ui/bits";

const PIE_COLORS = ["#6366f1", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6"];

export default function Analytics() {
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

  if (loading) return <Loading label="Loading analytics…" />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  const hasScreenings = data.resumes_processed > 0;
  const dist = Object.entries(data.score_distribution || {}).map(([range, count]) => ({ range, count }));
  const statusPie = Object.entries(data.status_counts || {}).map(([name, value]) => ({ name, value }));
  const biasPie = Object.entries(data.bias_by_category || {}).map(([name, value]) => ({ name, value }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">Analytics & Reports</h1>
          <p className="text-sm text-slate-500">
            Real aggregates from your screening data — rule-based processing, no fabricated numbers
          </p>
        </div>
        <button className="btn-secondary" onClick={() => downloadFile("/api/analytics/summary.csv")}
          disabled={!hasScreenings}>
          ⬇ Download screening summary
        </button>
      </div>

      {!hasScreenings ? (
        <div className="card">
          <EmptyState icon="📈" title="No data yet"
            hint="Upload resumes and run screening to see analytics."
            action={<Link to="/upload" className="btn-primary">Upload resumes</Link>} />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <Stat label="Resumes processed" value={data.resumes_processed} />
            <Stat label="Average screening score" value={data.avg_score ?? "—"} />
            <Stat label="Shortlisted" value={data.shortlisted} />
            <Stat label="Bias warnings identified" value={data.bias_warnings_total} />
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Candidate score distribution</h2>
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
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Screening status breakdown</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={statusPie} dataKey="value" nameKey="name" innerRadius={55} outerRadius={90}
                      paddingAngle={2}>
                      {statusPie.map((_, i) => <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />)}
                    </Pie>
                    <Legend />
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-3">Most frequently matched skills</h2>
              <SkillList items={data.top_matched_skills} empty="No screening data yet" tone="badge-green" />
            </div>
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-3">Common missing skills</h2>
              <SkillList items={data.top_missing_skills} empty="No missing-skill data yet" tone="badge-red" />
            </div>
          </div>

          {biasPie.length > 0 && (
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Bias warnings by category</h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={biasPie}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="value" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="card p-5">
      <div className="text-2xl font-bold text-slate-800">{value}</div>
      <div className="text-xs text-slate-500 mt-0.5">{label}</div>
    </div>
  );
}

function SkillList({ items, empty, tone }) {
  if (!items || items.length === 0) {
    return <p className="text-sm text-slate-400">{empty}</p>;
  }
  const max = items[0].count;
  return (
    <ul className="space-y-2">
      {items.map(({ skill, count }) => (
        <li key={skill} className="flex items-center gap-3">
          <span className={`${tone} w-40 truncate`}>{skill}</span>
          <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
            <div className="h-full bg-indigo-500 rounded-full"
              style={{ width: `${Math.round((count / max) * 100)}%` }} />
          </div>
          <span className="text-xs text-slate-500 w-8 text-right">{count}</span>
        </li>
      ))}
    </ul>
  );
}
