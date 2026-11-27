import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useToast } from "../components/ui/toast-context";
import { EmptyState, Spinner } from "../components/ui/bits";

export default function UploadResumes() {
  const [jobs, setJobs] = useState([]);
  const [jobId, setJobId] = useState("");
  const [files, setFiles] = useState([]);        // pending files
  const [results, setResults] = useState([]);    // upload results
  const [uploading, setUploading] = useState(false);
  const [candidates, setCandidates] = useState([]);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef(null);
  const toast = useToast();

  const refreshCandidates = () => {
    api.get("/api/candidates").then(setCandidates).catch(() => {});
  };

  useEffect(() => {
    api.get("/api/jobs").then((js) => {
      setJobs(js);
      if (js.length) setJobId(String(js[0].id));
    }).catch(() => {});
    refreshCandidates();
  }, []);

  const addFiles = (list) => {
    const arr = Array.from(list || []);
    for (const f of arr) {
      const ok = /\.(pdf|docx)$/i.test(f.name);
      if (!ok) {
        toast(`"${f.name}" is not a PDF or DOCX file and was skipped.`, "error");
        continue;
      }
      if (f.size > 10 * 1024 * 1024) {
        toast(`"${f.name}" exceeds the 10 MB limit and was skipped.`, "error");
        continue;
      }
      setFiles((prev) => [...prev, f]);
    }
  };

  const upload = async () => {
    if (files.length === 0) return;
    setUploading(true);
    setResults([]);
    const fd = new FormData();
    for (const f of files) fd.append("files", f);
    const qs = jobId ? `?job_id=${jobId}` : "";
    try {
      const res = await api.post(`/api/candidates/upload${qs}`, fd);
      setResults(res.results);
      const okCount = res.results.filter((r) => r.ok).length;
      const failCount = res.results.length - okCount;
      toast(`${okCount} resume${okCount === 1 ? "" : "s"} parsed` +
        (failCount ? `, ${failCount} failed` : ""), okCount ? "success" : "error");
      setFiles([]);
      refreshCandidates();
    } catch (e) {
      toast(e.message, "error");
    }
    setUploading(false);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Upload Resumes</h1>
        <p className="text-sm text-slate-500">
          Parsing is local and rule-based (section detection + a curated skill dictionary).
          Fields the parser cannot find are left empty — nothing is invented.
        </p>
      </div>

      <div className="card p-6 space-y-4">
        <div className="sm:max-w-sm">
          <label className="label">Assign uploads to a job opening (optional)</label>
          <select className="input" value={jobId} onChange={(e) => setJobId(e.target.value)}>
            <option value="">No position</option>
            {jobs.map((j) => <option key={j.id} value={j.id}>{j.title}</option>)}
          </select>
        </div>

        <div
          onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => { e.preventDefault(); setDragOver(false); addFiles(e.dataTransfer.files); }}
          onClick={() => inputRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors
            ${dragOver ? "border-indigo-500 bg-indigo-50" : "border-slate-300 hover:border-indigo-400 hover:bg-slate-50"}`}
        >
          <div className="text-4xl">📄</div>
          <p className="mt-2 text-sm font-medium text-slate-700">
            Drag & drop resumes here, or click to browse
          </p>
          <p className="text-xs text-slate-500 mt-1">PDF or DOCX only · up to 10 MB per file</p>
          <input ref={inputRef} type="file" multiple accept=".pdf,.docx" className="hidden"
            onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
        </div>

        {files.length > 0 && (
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-semibold text-slate-700">{files.length} file(s) ready</h3>
              <div className="flex gap-2">
                <button className="btn-secondary" onClick={() => setFiles([])}>Clear</button>
                <button className="btn-primary" onClick={upload} disabled={uploading}>
                  {uploading ? <><Spinner className="h-4 w-4" /> Parsing…</> : `Upload & parse ${files.length}`}
                </button>
              </div>
            </div>
            <ul className="text-sm text-slate-600 grid sm:grid-cols-2 gap-1">
              {files.map((f, i) => (
                <li key={i} className="flex items-center gap-2">
                  <span className="truncate">{f.name}</span>
                  <span className="text-xs text-slate-400">({(f.size / 1024).toFixed(0)} KB)</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {results.length > 0 && (
          <div className="rounded-lg border border-slate-200 divide-y divide-slate-100">
            {results.map((r, i) => (
              <div key={i} className="px-4 py-2.5 text-sm flex items-start gap-2">
                {r.ok ? <span className="text-emerald-600">✓</span> : <span className="text-red-600">✕</span>}
                <div className="min-w-0">
                  <span className="font-medium text-slate-700">{r.filename}</span>
                  {r.ok ? (
                    <Link to={`/candidates/${r.candidate_id}`} className="ml-2 text-indigo-600 hover:underline">
                      view candidate →
                    </Link>
                  ) : (
                    <div className="text-red-600">{r.error}</div>
                  )}
                  {r.ok && (r.warnings || []).length > 0 && (
                    <ul className="text-xs text-amber-600 mt-1">
                      {r.warnings.map((w, j) => <li key={j}>⚠ {w}</li>)}
                    </ul>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card p-5">
        <h2 className="text-sm font-semibold text-slate-700 mb-3">
          Recently parsed candidates ({candidates.length})
        </h2>
        {candidates.length === 0 ? (
          <EmptyState icon="👥" title="No candidates yet"
            hint="Uploaded and parsed resumes will appear here." />
        ) : (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {candidates.slice(0, 9).map((c) => (
              <Link key={c.id} to={`/candidates/${c.id}`}
                className="border border-slate-200 rounded-lg p-3 hover:border-indigo-300 hover:bg-indigo-50/40 transition-colors">
                <div className="font-medium text-slate-800 text-sm">{c.name}</div>
                <div className="text-xs text-slate-500 truncate">{c.email || "no email found"}</div>
                <div className="text-xs text-slate-500 mt-1">
                  {c.job_title || "No position"} · {c.total_years_experience} yrs
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
