import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  Radar, RadarChart, PolarAngleAxis, PolarGrid, Legend,
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
} from "recharts";
import { api } from "../lib/api";
import { Loading, EmptyState, ScoreBadge, ScoreRing, ErrorState } from "../components/ui/bits";

export default function Compare() {
  const location = useLocation();
  const preselected = location.state?.ids || [];
  const [candidates, setCandidates] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(preselected.slice(0, 3));

  useEffect(() => {
    api.get("/api/candidates")
      .then(setCandidates)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const [detailData, setDetailData] = useState([]);
  const selectedKey = selected.join(",");
  useEffect(() => {
    let cancelled = false;
    Promise.all(selectedKey.split(",").filter(Boolean).map((id) => api.get(`/api/candidates/${id}`)))
      .then((ds) => { if (!cancelled) setDetailData(ds); })
      .catch((e) => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [selectedKey]);

  if (loading) return <Loading label="Loading candidates…" />;
  if (error) return <ErrorState message={error} />;
  if (!candidates || candidates.length === 0) {
    return (
      <div className="card">
        <EmptyState icon="⚖️" title="Nothing to compare yet"
          hint="Upload and screen candidates first, then select up to three to compare."
          action={<a href="/upload" className="btn-primary">Upload resumes</a>} />
      </div>
    );
  }

  const toggle = (id) => {
    setSelected((ids) =>
      ids.includes(id) ? ids.filter((x) => x !== id)
        : ids.length >= 3 ? ids : [...ids, id]);
  };

  const metrics = detailData.length > 0 ? [
    { key: "overall", label: "Overall match" },
    { key: "skills", label: "Skills match" },
    { key: "experience", label: "Experience" },
    { key: "education", label: "Education" },
    { key: "projects", label: "Project relevance" },
    { key: "keywords", label: "Keywords" },
  ] : [];

  const radarData = metrics.map((m) => {
    const row = { metric: m.label };
    detailData.forEach((d) => {
      const s = d.latest_screening;
      row[d.name] = s ? Math.round(s[`${m.key === "overall" ? "overall" : m.key}_score`] ?? 0) : 0;
    });
    return row;
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Compare Candidates</h1>
        <p className="text-sm text-slate-500">Select up to 3 candidates to compare side by side</p>
      </div>

      <div className="card p-4">
        <div className="flex flex-wrap gap-2">
          {candidates.map((c) => (
            <button
              key={c.id}
              onClick={() => toggle(c.id)}
              disabled={!selected.includes(c.id) && selected.length >= 3}
              className={`rounded-lg border px-3 py-1.5 text-sm transition-colors disabled:opacity-40
                ${selected.includes(c.id)
                  ? "border-indigo-500 bg-indigo-50 text-indigo-700 font-medium"
                  : "border-slate-200 hover:border-indigo-300 text-slate-600"}`}
            >
              {selected.includes(c.id) ? "✓ " : "+ "}{c.name}
              {c.match_score != null && (
                <span className="ml-2 text-xs text-slate-400">{Math.round(c.match_score)}</span>
              )}
            </button>
          ))}
        </div>
        {selected.length > 0 && (
          <button className="text-xs text-slate-500 hover:underline mt-2"
            onClick={() => setSelected([])}>Clear selection</button>
        )}
      </div>

      {detailData.length === 0 ? (
        <EmptyState icon="☝️" title="Select candidates above"
          hint="Pick 2 or 3 candidates to see the side-by-side comparison." />
      ) : (
        <>
          <div className="grid lg:grid-cols-2 gap-6">
            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Score profile</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <RadarChart data={radarData}>
                    <PolarGrid stroke="#e2e8f0" />
                    <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11 }} />
                    <Radar dataKey={detailData[0]?.name} stroke="#6366f1" fill="#6366f1" fillOpacity={0.25} />
                    {detailData[1] && <Radar dataKey={detailData[1].name} stroke="#0ea5e9" fill="#0ea5e9" fillOpacity={0.2} />}
                    {detailData[2] && <Radar dataKey={detailData[2].name} stroke="#10b981" fill="#10b981" fillOpacity={0.15} />}
                    <Legend />
                    <Tooltip />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-semibold text-slate-700 mb-4">Overall scores</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={detailData.map((d) => ({
                    name: d.name,
                    score: Math.round(d.latest_screening?.overall_score ?? 0),
                  }))}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="score" fill="#6366f1" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="card overflow-x-auto">
            <table className="table-base">
              <thead>
                <tr>
                  <th>Metric</th>
                  {detailData.map((d) => (
                    <th key={d.id} className="text-indigo-600">
                      <a href={`/candidates/${d.id}`} className="hover:underline">{d.name}</a>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td className="font-medium">Overall match</td>
                  {detailData.map((d) => (
                    <td key={d.id}>
                      <div className="flex items-center gap-2">
                        <ScoreRing value={d.latest_screening?.overall_score} size={44} />
                      </div>
                    </td>
                  ))}
                </tr>
                {["skills", "experience", "education", "projects", "keywords"].map((k) => (
                  <tr key={k}>
                    <td className="font-medium capitalize">{k}</td>
                    {detailData.map((d) => (
                      <td key={d.id}>{Math.round(d.latest_screening?.[`${k}_score`] ?? 0)}</td>
                    ))}
                  </tr>
                ))}
                <tr>
                  <td className="font-medium">Experience (years)</td>
                  {detailData.map((d) => <td key={d.id}>{d.total_years_experience}</td>)}
                </tr>
                <tr>
                  <td className="font-medium">Missing required skills</td>
                  {detailData.map((d) => (
                    <td key={d.id}>
                      <div className="flex flex-wrap gap-1">
                        {(d.latest_screening?.missing_skills || []).map((m) => (
                          <span key={m} className="badge-red">{m}</span>
                        ))}
                        {(d.latest_screening?.missing_skills || []).length === 0 && "None"}
                      </div>
                    </td>
                  ))}
                </tr>
                <tr className="align-top">
                  <td className="font-medium">Strengths</td>
                  {detailData.map((d) => (
                    <td key={d.id}>
                      <ul className="list-disc list-inside text-xs text-slate-600">
                        {(d.latest_screening?.strengths || []).slice(0, 4).map((x, i) => <li key={i}>{x}</li>)}
                      </ul>
                    </td>
                  ))}
                </tr>
                <tr className="align-top">
                  <td className="font-medium">Areas for review</td>
                  {detailData.map((d) => (
                    <td key={d.id}>
                      <ul className="list-disc list-inside text-xs text-slate-600">
                        {(d.latest_screening?.areas_for_review || []).slice(0, 4).map((x, i) => <li key={i}>{x}</li>)}
                      </ul>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
