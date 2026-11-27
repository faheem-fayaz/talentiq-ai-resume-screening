/* API client — token stored in localStorage, base path /api via Caddy */
const TOKEN_KEY = "talentiq_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}
export function setToken(t) {
  if (t) localStorage.setItem(TOKEN_KEY, t);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  const res = await fetch(path, { ...options, headers });
  if (res.status === 401 && !path.includes("/auth/login")) {
    setToken("");
    window.dispatchEvent(new Event("talentiq:unauthorized"));
    throw new Error("Session expired — please log in again.");
  }
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!res.ok) {
    const detail = typeof data === "object" && data?.detail ? data.detail : `Request failed (${res.status})`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data;
}

export const api = {
  get: (path) => request(path),
  post: (path, body) =>
    request(path, { method: "POST", body: body instanceof FormData ? body : JSON.stringify(body) }),
  put: (path, body) => request(path, { method: "PUT", body: JSON.stringify(body) }),
  patch: (path, body) => request(path, { method: "PATCH", body: JSON.stringify(body) }),
  delete: (path) => request(path, { method: "DELETE" }),
};

export function resumeUrl(candidateId) {
  const t = getToken();
  return `/api/candidates/${candidateId}/resume${t ? `?token=${encodeURIComponent(t)}` : ""}`;
}
export function downloadFile(path) {
  const t = getToken();
  const sep = path.includes("?") ? "&" : "?";
  const a = document.createElement("a");
  a.href = `${path}${t ? `${sep}token=${encodeURIComponent(t)}` : ""}`;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
}
