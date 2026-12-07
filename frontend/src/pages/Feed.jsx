import React, { useEffect, useState } from "react";
import { api } from "../api.js";

const BADGE = {
  positive: "bg-emerald-900/60 text-emerald-300",
  neutral: "bg-slate-800 text-slate-300",
  negative: "bg-rose-900/60 text-rose-300",
};

export default function Feed() {
  const [posts, setPosts] = useState([]);
  const [sentiment, setSentiment] = useState("");

  useEffect(() => {
    const load = () => api.posts(sentiment ? `&sentiment=${sentiment}` : "").then(setPosts).catch(() => {});
    load();
    const t = setInterval(load, 5000);
    return () => clearInterval(t);
  }, [sentiment]);

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2">
        <select value={sentiment} onChange={(e) => setSentiment(e.target.value)} className="rounded-md border border-slate-700 bg-slate-900 px-2 py-1.5 text-sm">
          <option value="">Semua sentimen</option>
          <option value="negative">Negatif</option>
          <option value="neutral">Netral</option>
          <option value="positive">Positif</option>
        </select>
        <button
          onClick={() => confirm("Hapus semua data?") && api.clear().then(() => setPosts([]))}
          className="ml-auto rounded-md border border-rose-800 px-3 py-1.5 text-sm text-rose-300 hover:bg-rose-950"
        >
          Hapus semua data
        </button>
      </div>
      <div className="divide-y divide-slate-800 rounded-xl border border-slate-800 bg-slate-900">
        {posts.map((p) => (
          <article key={p.id} className="p-4">
            <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span className={`rounded px-2 py-0.5 ${BADGE[p.sentiment]}`}>{p.sentiment} · {p.score}</span>
              <span>{p.source}</span>
              {p.author && <span>@{p.author}</span>}
              {p.emotions.map((e) => <span key={e} className="rounded-full bg-slate-800 px-2 py-0.5">{e}</span>)}
              <span className="ml-auto" title="provider analisis">{p.provider}</span>
            </div>
            <p className="text-sm">{p.text}</p>
            {p.url && <a href={p.url} target="_blank" rel="noreferrer" className="text-xs text-sky-400 hover:underline">buka sumber</a>}
          </article>
        ))}
        {!posts.length && <p className="p-6 text-center text-sm text-slate-500">Belum ada data. Klik “Kumpulkan data sekarang” di Dashboard.</p>}
      </div>
    </div>
  );
}
