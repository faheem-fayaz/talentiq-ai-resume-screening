/* App shell: sidebar + topbar + routed pages */
import { useEffect, useState } from "react";
import { NavLink, Route, Routes, useNavigate } from "react-router-dom";
import {
  LayoutDashboard, Briefcase, UploadCloud, Users, GitCompareArrows,
  ShieldAlert, BarChart3, Settings, Menu, X, LogOut,
} from "lucide-react";
import { getToken, setToken, api } from "../../lib/api";
import { useToast } from "../ui/toast-context";
import Dashboard from "../../pages/Dashboard";
import Jobs from "../../pages/Jobs";
import UploadResumes from "../../pages/UploadResumes";
import Candidates from "../../pages/Candidates";
import CandidateDetail from "../../pages/CandidateDetail";
import Compare from "../../pages/Compare";
import BiasAnalysis from "../../pages/BiasAnalysis";
import Analytics from "../../pages/Analytics";
import SettingsPage from "../../pages/SettingsPage";
import Login from "../../pages/Login";

const NAV = [
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/jobs", label: "Jobs", icon: Briefcase },
  { to: "/upload", label: "Upload Resumes", icon: UploadCloud },
  { to: "/candidates", label: "Candidates", icon: Users },
  { to: "/compare", label: "Compare", icon: GitCompareArrows },
  { to: "/bias-analysis", label: "Bias Analysis", icon: ShieldAlert },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function Shell() {
  const [authed, setAuthed] = useState(!!getToken());
  const [user, setUser] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();

  useEffect(() => {
    if (!getToken()) return;
    api.get("/api/auth/me").then(setUser).catch(() => {});
    const onUnauthorized = () => {
      setAuthed(false);
      setUser(null);
    };
    window.addEventListener("talentiq:unauthorized", onUnauthorized);
    return () => window.removeEventListener("talentiq:unauthorized", onUnauthorized);
  }, []);

  if (!authed) {
    return (
      <Login
        onLoggedIn={(token, recruiter) => {
          setToken(token);
          setAuthed(true);
          setUser(recruiter);
        }}
      />
    );
  }

  const logout = () => {
    setToken("");
    setAuthed(false);
    toast("Logged out", "info");
    navigate("/dashboard");
  };

  const navItems = (
    <>
      {NAV.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`
            }
          >
            <Icon className="h-4 w-4 shrink-0" />
            {item.label}
          </NavLink>
        );
      })}
    </>
  );

  return (
    <div className="min-h-screen flex">
      {/* Desktop sidebar */}
      <aside className="hidden lg:flex w-60 shrink-0 flex-col bg-white border-r border-slate-200 px-4 py-5">
        <Brand />
        <nav className="mt-6 flex flex-col gap-1 flex-1">{navItems}</nav>
        {user && (
          <div className="border-t border-slate-200 pt-3 text-xs text-slate-500">
            <div className="font-semibold text-slate-700">{user.name}</div>
            <div className="truncate">{user.email}</div>
          </div>
        )}
      </aside>

      {/* Mobile sidebar drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-slate-900/50" onClick={() => setSidebarOpen(false)} />
          <aside className="relative w-64 h-full bg-white px-4 py-5 flex flex-col">
            <button className="absolute top-4 right-4 text-slate-400" onClick={() => setSidebarOpen(false)}>
              <X className="h-5 w-5" />
            </button>
            <Brand />
            <nav className="mt-6 flex flex-col gap-1 flex-1">{navItems}</nav>
          </aside>
        </div>
      )}

      {/* Main column */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-40 flex items-center gap-3 bg-white/90 backdrop-blur border-b border-slate-200 px-4 lg:px-8 py-3">
          <button className="lg:hidden text-slate-600" onClick={() => setSidebarOpen(true)}>
            <Menu className="h-6 w-6" />
          </button>
          <div className="lg:hidden font-bold text-indigo-600">TalentIQ</div>
          <div className="hidden lg:block text-sm text-slate-500">
            AI Resume Screening — decision support for human recruiters
          </div>
          <div className="ml-auto flex items-center gap-3">
            <span className="hidden sm:block text-xs text-slate-500">{user?.email}</span>
            <button className="btn-secondary !py-1.5" onClick={logout} title="Log out">
              <LogOut className="h-4 w-4" /> <span className="hidden sm:inline">Log out</span>
            </button>
          </div>
        </header>
        <main className="flex-1 p-4 lg:p-8 max-w-[1400px] w-full mx-auto">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/jobs" element={<Jobs />} />
            <Route path="/upload" element={<UploadResumes />} />
            <Route path="/candidates" element={<Candidates />} />
            <Route path="/candidates/:id" element={<CandidateDetail />} />
            <Route path="/compare" element={<Compare />} />
            <Route path="/bias-analysis" element={<BiasAnalysis />} />
            <Route path="/analytics" element={<Analytics />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Dashboard />} />
          </Routes>
        </main>
        <footer className="px-4 lg:px-8 py-3 text-[11px] text-slate-400 border-t border-slate-200">
          TalentIQ scores are transparent, rule-based decision support for human review — not
          automated hiring decisions. Protected characteristics are excluded from scoring.
        </footer>
      </div>
    </div>
  );
}

function Brand() {
  return (
    <div className="flex items-center gap-2 px-2">
      <div className="h-8 w-8 rounded-lg bg-indigo-600 text-white flex items-center justify-center font-bold">
        TI
      </div>
      <div>
        <div className="font-bold text-slate-800 leading-tight">TalentIQ</div>
        <div className="text-[10px] uppercase tracking-wider text-slate-400">Resume Screening</div>
      </div>
    </div>
  );
}
