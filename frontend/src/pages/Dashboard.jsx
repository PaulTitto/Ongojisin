import React, { useCallback, useEffect, useState } from "react";
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { api } from "../api.js";

const COLORS = { positive: "#34d399", neutral: "#94a3b8", negative: "#f43f5e" };
const LEVEL = {
  normal: "border-emerald-700 bg-emerald-950/50 text-emerald-200",
  warning: "border-amber-600 bg-amber-950/50 text-amber-200",
  critical: "border-rose-600 bg-rose-950/60 text-rose-200",
};

function Card({ title, children, className = "" }) {
  return (
    <section className={`rounded-xl border border-slate-800 bg-slate-900 p-4 ${className}`}>
      {title && <h2 className="mb-3 text-sm font-medium text-slate-300">{title}</h2>}
      {children}
    </section>
  );
}

export default function Dashboard() {
  const [hours, setHours] = useState(24);
  const [stats, setStats] = useState(null);
  const [alert, setAlert] = useState(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [report, setReport] = useState(null);

  const load = useCallback(async () => {
    try {
      const [s, a] = await Promise.all([api.stats(hours), api.alerts()]);
      setStats(s);
      setAlert(a);
    } catch (e) {
      setMsg(`Gagal memuat: ${e.message}`);
    }
  }, [hours]);

  useEffect(() => {
    load();
    const t = setInterval(load, 5000); // near real-time polling
    return () => clearInterval(t);
  }, [load]);

  const collect = async () => {
    setBusy("collect");
    setMsg("");
    try {
      const r = await api.collect();
      const errs = Object.entries(r.errors).map(([k, v]) => `${k}: ${v}`).join(" | ");
      setMsg(`${r.added} post baru.${errs ? " Masalah → " + errs : ""}`);
      await load();
    } catch (e) {
      setMsg(e.message);
    }
    setBusy("");
  };

  const makeReport = async () => {
    setBusy("report");
    setMsg("");
    try {
      setReport(await api.report(hours));
    } catch (e) {
      setMsg(e.message);
    }
    setBusy("");
  };

  const pie = stats ? Object.entries(stats.by_sentiment).map(([name, value]) => ({ name, value })) : [];
  const emo = stats ? Object.entries(stats.emotions).map(([name, value]) => ({ name, value })) : [];
  const timeline = stats?.timeline.map((t) => ({
    ...t, label: new Date(t.time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  }));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <select
          value={hours}
          onChange={(e) => setHours(+e.target.value)}
          className="rounded-md border border-slate-700 bg-slate-900 px-2 py-1.5 text-sm"
        >
          <option value={1}>1 jam</option>
          <option value={6}>6 jam</option>
          <option value={24}>24 jam</option>
          <option value={168}>7 hari</option>
        </select>
        <button onClick={collect} disabled={!!busy} className="rounded-md bg-sky-600 px-3 py-1.5 text-sm font-medium hover:bg-sky-500 disabled:opacity-50">
          {busy === "collect" ? "Mengumpulkan…" : "Kumpulkan data sekarang"}
        </button>
        <button onClick={makeReport} disabled={!!busy} className="rounded-md bg-violet-600 px-3 py-1.5 text-sm font-medium hover:bg-violet-500 disabled:opacity-50">
          {busy === "report" ? "Membuat laporan…" : "Buat laporan & rekomendasi"}
        </button>
        {msg && <span className="text-sm text-slate-400">{msg}</span>}
      </div>

      {alert && (
        <div className={`rounded-xl border p-4 ${LEVEL[alert.level]}`}>
          <div className="flex flex-wrap items-baseline gap-x-4">
            <b className="uppercase tracking-wide">{alert.level}</b>
            <span>{alert.message}</span>
            <span className="text-xs opacity-80">
              {alert.recent_posts} post / {alert.window_minutes} mnt · negatif {Math.round(alert.negative_ratio * 100)}%
              (baseline {Math.round(alert.baseline_negative_ratio * 100)}%)
              {alert.top_negative_emotions.length > 0 && ` · emosi: ${alert.top_negative_emotions.join(", ")}`}
            </span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <Card title="Total post"><p className="text-3xl font-semibold">{stats?.total ?? "–"}</p></Card>
        <Card title="Skor rata-rata"><p className="text-3xl font-semibold">{stats?.avg_score ?? "–"}</p></Card>
        <Card title="Negatif"><p className="text-3xl font-semibold text-rose-400">{stats?.by_sentiment.negative ?? 0}</p></Card>
        <Card title="Positif"><p className="text-3xl font-semibold text-emerald-400">{stats?.by_sentiment.positive ?? 0}</p></Card>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <Card title="Sentimen dari waktu ke waktu" className="md:col-span-2">
          <div className="h-64">
            <ResponsiveContainer>
              <AreaChart data={timeline}>
                <CartesianGrid stroke="#1e293b" />
                <XAxis dataKey="label" stroke="#64748b" fontSize={12} />
                <YAxis stroke="#64748b" fontSize={12} allowDecimals={false} />
                <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
                <Legend />
                {["positive", "neutral", "negative"].map((k) => (
                  <Area key={k} type="monotone" dataKey={k} stackId="1" stroke={COLORS[k]} fill={COLORS[k]} fillOpacity={0.4} />
                ))}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Distribusi sentimen">
          <div className="h-64">
            <ResponsiveContainer>
              <PieChart>
                <Pie data={pie} dataKey="value" nameKey="name" innerRadius={50} outerRadius={85}>
                  {pie.map((p) => <Cell key={p.name} fill={COLORS[p.name]} />)}
                </Pie>
                <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Emosi nuansial">
          <div className="h-56">
            <ResponsiveContainer>
              <BarChart data={emo} layout="vertical" margin={{ left: 20 }}>
                <CartesianGrid stroke="#1e293b" />
                <XAxis type="number" stroke="#64748b" fontSize={12} allowDecimals={false} />
                <YAxis type="category" dataKey="name" stroke="#64748b" fontSize={12} width={70} />
                <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155" }} />
                <Bar dataKey="value" fill="#38bdf8" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card title="Topik & sumber">
          <div className="flex flex-wrap gap-2">
            {Object.entries(stats?.topics ?? {}).map(([t, n]) => (
              <span key={t} className="rounded-full bg-slate-800 px-2.5 py-1 text-xs">#{t} <b>{n}</b></span>
            ))}
            {!Object.keys(stats?.topics ?? {}).length && <span className="text-sm text-slate-500">Belum ada topik.</span>}
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            {Object.entries(stats?.by_source ?? {}).map(([s, n]) => (
              <span key={s} className="rounded-md border border-slate-700 px-2 py-1 text-xs">{s}: <b>{n}</b></span>
            ))}
          </div>
        </Card>
      </div>

      {report && (
        <Card title={`Laporan & rekomendasi · ${report.generated_by}`}>
          <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">{report.report}</div>
        </Card>
      )}
    </div>
  );
}
