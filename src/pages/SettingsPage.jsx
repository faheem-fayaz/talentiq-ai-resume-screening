import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useToast } from "../components/ui/toast-context";
import { Loading, Spinner } from "../components/ui/bits";

const COMPONENTS = ["skills", "experience", "education", "projects", "keywords"];

export default function SettingsPage() {
  const [settings, setSettings] = useState(null);
  const [weights, setWeights] = useState(null);
  const [cap, setCap] = useState(10);
  const [saving, setSaving] = useState(false);
  const toast = useToast();

  useEffect(() => {
    api.get("/api/settings").then((s) => {
      setSettings(s);
      setWeights({ ...s.weights });
      setCap(s.file_size_cap_mb);
    }).catch((e) => toast(e.message, "error"));
  }, [toast]);

  if (!settings || !weights) return <Loading label="Loading settings…" />;

  const total = COMPONENTS.reduce((acc, k) => acc + (Number(weights[k]) || 0), 0);

  const setW = (k, value) => {
    setWeights((w) => {
      const next = { ...w, [k]: value };
      // auto-normalize so the total is always exactly 100
      const changedTotal = COMPONENTS.reduce((a, key) => a + (Number(next[key]) || 0), 0);
      if (changedTotal > 0) {
        const factor = 100 / changedTotal;
        for (const key of COMPONENTS) {
          next[key] = Math.round((Number(next[key]) || 0) * factor * 10) / 10;
        }
        // fix rounding drift on the last component
        const drift = Math.round((100 - COMPONENTS.reduce((a, key) => a + next[key], 0)) * 10) / 10;
        next[COMPONENTS[COMPONENTS.length - 1]] =
          Math.round((next[COMPONENTS[COMPONENTS.length - 1]] + drift) * 10) / 10;
      }
      return next;
    });
  };

  const save = async () => {
    setSaving(true);
    try {
      const res = await api.put("/api/settings", {
        weights, file_size_cap_mb: Number(cap),
      });
      setWeights({ ...res.weights });
      setCap(res.file_size_cap_mb);
      toast("Settings saved — new screening runs will use these defaults", "success");
    } catch (e) { toast(e.message, "error"); }
    setSaving(false);
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">Settings</h1>
        <p className="text-sm text-slate-500">Default scoring weights, upload limits, and disclosures</p>
      </div>

      <div className="card p-6 space-y-5">
        <h2 className="text-sm font-semibold text-slate-700">Default scoring weights</h2>
        <p className="text-xs text-slate-500">
          Weights are automatically normalized to sum to exactly 100%. Defaults:
          skills 40 · experience 25 · education 15 · projects 10 · keywords 10.
        </p>
        {COMPONENTS.map((k) => (
          <div key={k} className="flex items-center gap-4">
            <span className="text-sm text-slate-600 w-28 capitalize">{k}</span>
            <input type="range" min="0" max="100" step="1" value={weights[k] || 0}
              onChange={(e) => setW(k, Number(e.target.value))}
              className="flex-1 accent-indigo-600" />
            <span className="text-sm font-semibold text-slate-700 w-14 text-right">
              {Math.round((weights[k] || 0) * 10) / 10}%
            </span>
          </div>
        ))}
        <div className={`text-sm font-medium ${Math.abs(total - 100) < 0.5 ? "text-emerald-600" : "text-red-600"}`}>
          Total: {Math.round(total * 10) / 10}% (auto-normalized to 100%)
        </div>
      </div>

      <div className="card p-6 space-y-4">
        <h2 className="text-sm font-semibold text-slate-700">Upload limits</h2>
        <div className="flex items-center gap-3">
          <label className="text-sm text-slate-600">Max resume file size (MB)</label>
          <input className="input max-w-[100px]" type="number" min="1" max="50" value={cap}
            onChange={(e) => setCap(e.target.value)} />
        </div>
        <p className="text-xs text-slate-500">
          Accepted file types are always PDF and DOCX only. Files are stored privately and are
          served only through authenticated links.
        </p>
      </div>

      <div className="card p-6 space-y-3">
        <h2 className="text-sm font-semibold text-slate-700">How TalentIQ works (disclosure)</h2>
        <p className="text-sm text-slate-600">{settings.disclosure}</p>
        <div className="rounded-lg bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-800">
          <b>Data minimization & deletion:</b> only resume text and parsed profile fields are stored.
          Candidate records and their resume files can be deleted at any time from the candidate
          page — deletion removes both permanently.
        </div>
      </div>

      <div className="flex justify-end">
        <button className="btn-primary" onClick={save} disabled={saving}>
          {saving ? <><Spinner className="h-4 w-4" /> Saving…</> : "Save settings"}
        </button>
      </div>
    </div>
  );
}
