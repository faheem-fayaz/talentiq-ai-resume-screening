import { useState } from "react";
import { api } from "../lib/api";
import { Spinner } from "../components/ui/bits";

export default function Login({ onLoggedIn }) {
  const [email, setEmail] = useState("recruiter@talentiq.local");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const res = await api.post("/api/auth/login", { email, password });
      onLoggedIn(res.token, res.recruiter);
    } catch (err) {
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 p-4">
      <div className="card w-full max-w-md p-8">
        <div className="flex items-center gap-2 mb-6">
          <div className="h-10 w-10 rounded-lg bg-indigo-600 text-white flex items-center justify-center font-bold">
            TI
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-800">TalentIQ</h1>
            <p className="text-xs text-slate-500">AI Resume Screening System</p>
          </div>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="label" htmlFor="email">Email</label>
            <input id="email" className="input" type="email" required value={email}
              onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
          </div>
          <div>
            <label className="label" htmlFor="password">Password</label>
            <input id="password" className="input" type="password" required value={password}
              onChange={(e) => setPassword(e.target.value)} autoComplete="current-password"
              placeholder="Your recruiter password" />
          </div>
          {error && (
            <div className="rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm px-3 py-2">
              {error}
            </div>
          )}
          <button className="btn-primary w-full justify-center" disabled={busy}>
            {busy ? <><Spinner className="h-4 w-4" /> Signing in…</> : "Sign in"}
          </button>
        </form>
        <p className="mt-4 text-xs text-slate-400 text-center">
          Default demo account: recruiter@talentiq.local / talentiq123
        </p>
      </div>
    </div>
  );
}
