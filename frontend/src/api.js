async function req(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  stats: (hours = 24) => req(`/stats?hours=${hours}`),
  alerts: () => req("/alerts"),
  posts: (params = "") => req(`/posts?limit=100${params}`),
  collect: () => req("/collect", { method: "POST", body: {} }),
  report: (hours = 24) => req(`/report?hours=${hours}`, { method: "POST" }),
  clear: () => req("/posts", { method: "DELETE" }),
  settings: () => req("/settings"),
  saveSettings: (body) => req("/settings", { method: "PUT", body }),
  testAnalyzer: () => req("/settings/test", { method: "POST" }),
  sources: () => req("/sources"),
};
