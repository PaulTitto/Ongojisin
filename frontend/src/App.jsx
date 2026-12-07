import React, { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Dashboard from "./pages/Dashboard.jsx";
import Feed from "./pages/Feed.jsx";
import Settings from "./pages/Settings.jsx";

const TABS = [
  ["dashboard", "Dashboard"],
  ["feed", "Feed"],
  ["settings", "Settings"],
];

export default function App() {
  const [tab, setTab] = useState("dashboard");
  const [health, setHealth] = useState(null);

  const loadHealth = useCallback(() => {
    fetch("/api/health").then((r) => r.json()).then(setHealth).catch(() => setHealth(null));
  }, []);
  useEffect(loadHealth, [loadHealth, tab]);

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-800 bg-slate-900/60 backdrop-blur sticky top-0 z-10">
        <div className="mx-auto max-w-6xl flex items-center gap-6 px-4 py-3">
          <div>
            <h1 className="text-lg font-semibold leading-tight">The Ongojisin</h1>
            <p className="text-xs text-slate-400">Insight to Action</p>
          </div>
          <nav className="flex gap-1">
            {TABS.map(([id, label]) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`px-3 py-1.5 rounded-md text-sm ${
                  tab === id ? "bg-sky-600 text-white" : "text-slate-300 hover:bg-slate-800"
                }`}
              >
                {label}
              </button>
            ))}
          </nav>
          <div className="ml-auto text-xs text-slate-400">
            {health ? (
              <span>
                <span className="inline-block h-2 w-2 rounded-full bg-emerald-400 mr-1" />
                API online · analyzer: <b className="text-slate-200">{health.analyzer}</b>
              </span>
            ) : (
              <span>
                <span className="inline-block h-2 w-2 rounded-full bg-rose-500 mr-1" />
                API offline
              </span>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        {tab === "dashboard" && <Dashboard />}
        {tab === "feed" && <Feed />}
        {tab === "settings" && <Settings onSaved={loadHealth} />}
      </main>
    </div>
  );
}
