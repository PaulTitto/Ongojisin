import React, { useEffect, useState } from "react";
import { api } from "../api.js";

const input = "w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm focus:border-sky-500 focus:outline-none";

function Field({ label, hint, children }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm text-slate-300">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-slate-500">{hint}</span>}
    </label>
  );
}

function Section({ title, children }) {
  return (
    <section className="space-y-3 rounded-xl border border-slate-800 bg-slate-900 p-4">
      <h2 className="font-medium">{title}</h2>
      {children}
    </section>
  );
}

export default function Settings({ onSaved }) {
  const [s, setS] = useState(null);
  const [sources, setSources] = useState([]);
  const [status, setStatus] = useState("");

  const load = async () => {
    setS(await api.settings());
    setSources(await api.sources());
  };
  useEffect(() => { load(); }, []);
  if (!s) return <p className="text-slate-400">Memuat…</p>;

  const set = (k) => (e) => setS({ ...s, [k]: e.target.type === "number" ? +e.target.value : e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const list = (k) => (e) => setS({ ...s, [k]: e.target.value.split(",").map((x) => x.trim()).filter(Boolean) });
  const toggleSource = (name) =>
    setS({ ...s, enabled_sources: s.enabled_sources.includes(name) ? s.enabled_sources.filter((x) => x !== name) : [...s.enabled_sources, name] });

  const save = async () => {
    setStatus("Menyimpan…");
    try {
      setS(await api.saveSettings(s));
      setSources(await api.sources());
      onSaved?.();
      setStatus("Tersimpan ✔");
    } catch (e) {
      setStatus(`Gagal: ${e.message}`);
    }
  };

  const test = async () => {
    setStatus("Menguji analyzer…");
    try {
      await api.saveSettings(s);
      const r = await api.testAnalyzer();
      setStatus(
        r.ok
          ? `OK — dijawab oleh ${r.used}: ${r.sample.sentiment} (${r.sample.score}) ${r.sample.emotions.join(", ")}`
          : `Provider ${r.requested} gagal, fallback ke ${r.used}. Cek endpoint/key/deployment (lihat log backend).`
      );
    } catch (e) {
      setStatus(`Gagal: ${e.message}`);
    }
  };

  return (
    <div className="space-y-4">
      <Section title="Analisis sentimen (AI)">
        <Field label="Provider">
          <select className={input} value={s.analyzer_provider} onChange={set("analyzer_provider")}>
            <option value="mock">Mock (offline, untuk demo)</option>
            <option value="foundry">Azure AI Foundry (LLM)</option>
            <option value="azure_language">Azure AI Language</option>
          </select>
        </Field>
        {s.analyzer_provider === "foundry" && (
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Foundry endpoint" hint="https://<resource>.openai.azure.com">
              <input className={input} value={s.foundry_endpoint} onChange={set("foundry_endpoint")} />
            </Field>
            <Field label="Deployment / model name">
              <input className={input} value={s.foundry_deployment} onChange={set("foundry_deployment")} />
            </Field>
            <Field label="API key" hint="Kosongkan untuk memakai Entra ID / managed identity (disarankan di Azure).">
              <input className={input} type="password" value={s.foundry_api_key} onChange={set("foundry_api_key")} />
            </Field>
          </div>
        )}
        {s.analyzer_provider === "azure_language" && (
          <div className="grid gap-3 md:grid-cols-2">
            <Field label="Language endpoint" hint="https://<resource>.cognitiveservices.azure.com">
              <input className={input} value={s.language_endpoint} onChange={set("language_endpoint")} />
            </Field>
            <Field label="Language key">
              <input className={input} type="password" value={s.language_key} onChange={set("language_key")} />
            </Field>
          </div>
        )}
        <button onClick={test} className="rounded-md border border-slate-600 px-3 py-1.5 text-sm hover:bg-slate-800">Simpan & uji koneksi</button>
      </Section>

      <Section title="Sumber data media sosial">
        <div className="grid gap-2 md:grid-cols-2">
          {sources.map((src) => (
            <label key={src.name} className="flex items-start gap-3 rounded-lg border border-slate-800 p-3">
              <input type="checkbox" className="mt-1" checked={s.enabled_sources.includes(src.name)} onChange={() => toggleSource(src.name)} />
              <span className="text-sm">
                <b>{src.label}</b>{" "}
                <span className={src.configured ? "text-emerald-400" : "text-amber-400"}>
                  {src.configured ? "siap" : "belum siap"}
                </span>
                <span className="block text-xs text-slate-500">{src.note}</span>
              </span>
            </label>
          ))}
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          <Field label="Kata kunci (pisahkan koma)">
            <input className={input} value={s.keywords.join(", ")} onChange={list("keywords")} />
          </Field>
          <Field label="Post per sumber per kata kunci">
            <input className={input} type="number" min={1} max={100} value={s.posts_per_source} onChange={set("posts_per_source")} />
          </Field>
          <Field label="Reddit client id"><input className={input} value={s.reddit_client_id} onChange={set("reddit_client_id")} /></Field>
          <Field label="Reddit client secret"><input className={input} type="password" value={s.reddit_client_secret} onChange={set("reddit_client_secret")} /></Field>
          <Field label="YouTube API key"><input className={input} type="password" value={s.youtube_api_key} onChange={set("youtube_api_key")} /></Field>
          <Field label="X bearer token"><input className={input} type="password" value={s.x_bearer_token} onChange={set("x_bearer_token")} /></Field>
          <Field label="Bluesky handle"><input className={input} value={s.bluesky_handle} onChange={set("bluesky_handle")} /></Field>
          <Field label="Bluesky app password"><input className={input} type="password" value={s.bluesky_app_password} onChange={set("bluesky_app_password")} /></Field>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={s.auto_collect} onChange={set("auto_collect")} /> Kumpulkan otomatis
          </label>
          <label className="flex items-center gap-2 text-sm">
            tiap
            <input className={`${input} !w-24`} type="number" min={15} value={s.collect_interval_seconds} onChange={set("collect_interval_seconds")} /> detik
          </label>
        </div>
      </Section>

      <Section title="Deteksi krisis">
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Jendela (menit)"><input className={input} type="number" min={1} value={s.crisis_window_minutes} onChange={set("crisis_window_minutes")} /></Field>
          <Field label="Minimal post"><input className={input} type="number" min={1} value={s.crisis_min_posts} onChange={set("crisis_min_posts")} /></Field>
          <Field label="Ambang negatif (0-1)"><input className={input} type="number" step="0.05" min={0} max={1} value={s.crisis_negative_threshold} onChange={set("crisis_negative_threshold")} /></Field>
          <Field label="Faktor lonjakan"><input className={input} type="number" step="0.5" min={1} value={s.crisis_spike_factor} onChange={set("crisis_spike_factor")} /></Field>
        </div>
      </Section>

      <div className="flex items-center gap-3">
        <button onClick={save} className="rounded-md bg-sky-600 px-4 py-2 text-sm font-medium hover:bg-sky-500">Simpan pengaturan</button>
        <span className="text-sm text-slate-400">{status}</span>
      </div>
    </div>
  );
}
