"""The Ongojisin: Insight to Action - API."""
from __future__ import annotations

import asyncio
import json
import logging
from collections import Counter
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import crisis, store
from .analyzer import analyze_batch, foundry_chat
from .config import get_settings, public_view, update_settings
from .connectors import REGISTRY

log = logging.getLogger("ongojisin")
logging.basicConfig(level=logging.INFO)


async def collect(keywords: list[str] | None = None, sources: list[str] | None = None) -> dict:
    s = get_settings()
    keywords = keywords or s.keywords
    sources = sources or s.enabled_sources
    added, errors = 0, {}
    for name in sources:
        conn = REGISTRY.get(name)
        if not conn:
            errors[name] = "sumber tidak dikenal"
            continue
        if not conn.configured(s):
            errors[name] = "kredensial belum diisi"
            continue
        for kw in keywords:
            try:
                raws = await conn.fetch(kw, s, s.posts_per_source)
            except Exception as exc:  # noqa: BLE001
                errors[name] = str(exc)[:200]
                log.warning("connector %s failed: %s", name, exc)
                continue
            seen = store.existing_ids(name, [r.external_id for r in raws])
            fresh = [r for r in raws if r.external_id not in seen and r.text.strip()]
            for raw, analysis in zip(fresh, await analyze_batch([r.text for r in fresh], s)):
                added += store.insert_post(raw, analysis)
    return {"added": added, "errors": errors}


async def _auto_loop():
    while True:
        s = get_settings()
        if s.auto_collect:
            try:
                await collect()
            except Exception:  # noqa: BLE001
                log.exception("auto collect failed")
        await asyncio.sleep(max(15, s.collect_interval_seconds))


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_auto_loop())
    yield
    task.cancel()


app = FastAPI(title="The Ongojisin", version="0.1.0", lifespan=lifespan)


@app.get("/api/health")
def health():
    s = get_settings()
    return {"status": "ok", "analyzer": s.analyzer_provider}


# ----------------------------------------------------------------- settings
@app.get("/api/settings")
def read_settings():
    return public_view(get_settings())


@app.put("/api/settings")
def write_settings(patch: dict):
    return public_view(update_settings(patch))


@app.post("/api/settings/test")
async def test_analyzer():
    s = get_settings()
    [res] = await analyze_batch(["Aplikasinya lemot banget, kecewa saya!"], s)
    ok = res.provider == s.analyzer_provider or s.analyzer_provider == "mock"
    return {"ok": ok, "requested": s.analyzer_provider, "used": res.provider, "sample": res.model_dump()}


@app.get("/api/sources")
def sources():
    s = get_settings()
    return [
        {"name": c.name, "label": c.label, "note": c.note, "configured": c.configured(s), "enabled": c.name in s.enabled_sources}
        for c in REGISTRY.values()
    ]


# --------------------------------------------------------------------- data
class CollectRequest(BaseModel):
    keywords: list[str] | None = None
    sources: list[str] | None = None


@app.post("/api/collect")
async def run_collect(req: CollectRequest | None = None):
    req = req or CollectRequest()
    return await collect(req.keywords, req.sources)


@app.get("/api/posts")
def posts(limit: int = 50, source: str | None = None, sentiment: str | None = None):
    return store.list_posts(min(limit, 200), source, sentiment)


@app.delete("/api/posts")
def clear_posts():
    store.clear()
    return {"ok": True}


def _stats(hours: int) -> dict:
    now = datetime.now(timezone.utc)
    rows = store.posts_between(now - timedelta(hours=hours))
    bucket_minutes = 5 if hours <= 1 else 15 if hours <= 6 else 60
    series: dict[str, Counter] = {}
    for p in rows:
        t = datetime.fromisoformat(p["ingested_at"])
        t = t.replace(minute=(t.minute // bucket_minutes * bucket_minutes) if bucket_minutes < 60 else 0, second=0, microsecond=0)
        series.setdefault(t.isoformat(), Counter())[p["sentiment"]] += 1
    timeline = [
        {"time": k, "positive": v["positive"], "negative": v["negative"], "neutral": v["neutral"]}
        for k, v in sorted(series.items())
    ]
    return {
        "hours": hours,
        "total": len(rows),
        "avg_score": round(sum(p["score"] for p in rows) / len(rows), 3) if rows else 0,
        "by_sentiment": dict(Counter(p["sentiment"] for p in rows)),
        "by_source": dict(Counter(p["source"] for p in rows)),
        "emotions": dict(Counter(e for p in rows for e in p["emotions"]).most_common(8)),
        "topics": dict(Counter(t for p in rows for t in p["topics"]).most_common(10)),
        "timeline": timeline,
    }


@app.get("/api/stats")
def stats(hours: int = 24):
    return _stats(max(1, min(hours, 24 * 30)))


@app.get("/api/alerts")
def alerts():
    return crisis.detect(get_settings())


@app.post("/api/report")
async def report(hours: int = 24):
    """Executive summary + recommended actions (generative)."""
    s = get_settings()
    st = _stats(hours)
    alert = crisis.detect(s)
    samples = [p["text"][:200] for p in store.list_posts(200) if p["sentiment"] == "negative"][:8]
    if st["total"] == 0:
        raise HTTPException(400, "Belum ada data. Jalankan pengumpulan data dulu.")

    facts = json.dumps({"stats": {k: st[k] for k in ("total", "avg_score", "by_sentiment", "by_source", "emotions", "topics")},
                        "alert": alert, "negative_samples": samples}, ensure_ascii=False)
    if s.analyzer_provider == "foundry":
        try:
            text = await foundry_chat(
                "Kamu konsultan strategi komunikasi brand. Dari data sentimen berikut tulis dalam Bahasa Indonesia: "
                "1) Ringkasan tren (2-3 kalimat), 2) Penyebab utama sentimen negatif, "
                "3) 3-5 rekomendasi tindakan yang konkret & berurutan prioritas, 4) Draf singkat respons publik. "
                "Gunakan hanya fakta dari data; jangan mengarang angka.",
                facts, s)
            return {"generated_by": f"foundry:{s.foundry_deployment}", "report": text}
        except Exception as exc:  # noqa: BLE001
            log.warning("report generation failed: %s", exc)

    neg = st["by_sentiment"].get("negative", 0)
    pct = round(100 * neg / st["total"])
    top = ", ".join(list(st["emotions"])[:3]) or "-"
    text = (
        f"**Ringkasan (template, bukan AI generatif)**\n\n"
        f"- {st['total']} post dianalisis dalam {hours} jam terakhir; {pct}% negatif, skor rata-rata {st['avg_score']}.\n"
        f"- Emosi dominan: {top}.\n- Status peringatan: **{alert['level']}** — {alert['message']}\n\n"
        f"Aktifkan provider `foundry` di Settings untuk laporan dan rekomendasi yang dihasilkan model generatif."
    )
    return {"generated_by": "template", "report": text}


# ------------------------------------------------------- frontend (built SPA)
_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _DIST.exists():
    app.mount("/assets", StaticFiles(directory=_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = _DIST / path
        return FileResponse(f if path and f.is_file() else _DIST / "index.html")
