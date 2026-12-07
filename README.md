# The Ongojisin — Insight to Action

Pemantauan sentimen media sosial real-time dengan analisis emosi nuansial, deteksi krisis, dan laporan
rekomendasi — berbasis **Azure AI Foundry** (LLM) dan web (React + FastAPI).

```
Connectors (Reddit, YouTube, Bluesky, X, dummy)
        │  scraping/API resmi
        ▼
FastAPI ── Analyzer (mock | Azure AI Foundry | Azure AI Language) ──► SQLite / PostgreSQL
        │                                                        │
        ├── Crisis detector (rolling window + spike)             │
        └── /api/report (Foundry → ringkasan + rekomendasi) ◄────┘
        ▼
React dashboard (polling 5 dtk) + halaman Settings
```

## Jalankan lokal (tanpa Azure, data dummy)

Prasyarat: Python 3.11+ dan Node.js 20+.

```powershell
# Terminal 1 — backend
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Buka http://localhost:5173 → **Kumpulkan data sekarang** (sumber `dummy`, analyzer `mock`).

Tes backend: `cd backend; .venv\Scripts\python.exe -m pytest -q`

> Catatan Windows: gunakan Node.js **22 LTS**. Node 26 + npm 11 bisa gagal dengan error
> `Class extends value undefined`. Mode produksi satu-port: `npm run build` di `frontend`, lalu
> jalankan backend — web otomatis disajikan di http://localhost:8000.

## Pindah ke Azure AI Foundry (lewat web Settings)

1. Di https://ai.azure.com buat project, deploy model (mis. `gpt-4o-mini`).
2. Web → **Settings** → provider `Azure AI Foundry`, isi endpoint (`https://<resource>.openai.azure.com`),
   deployment name, dan API key → **Simpan & uji koneksi**.
3. Di Azure, kosongkan API key: aplikasi memakai managed identity (peran *Cognitive Services OpenAI User*).

## Deploy ke Azure (Container Apps)

```powershell
azd auth login
azd up      # membuat AI Foundry + model, ACR, Container Apps, managed identity, lalu deploy
```

## Sumber media sosial

| Sumber | Status | Kredensial |
|---|---|---|
| dummy | siap | – |
| Reddit | siap | client id + secret (reddit.com/prefs/apps) |
| YouTube | siap | YouTube Data API v3 key |
| Bluesky | siap | handle + app password |
| X/Twitter | siap | Bearer token (API berbayar) |
| Instagram, TikTok | slot saja | tidak ada API pencarian publik |

Tambah platform: buat subclass `Connector` di `backend/app/connectors/__init__.py`.

## Catatan

- Hanya data publik via API resmi; patuhi ketentuan tiap platform dan UU PDP.
- SQLite cukup untuk demo; untuk produksi ganti ke Azure Database for PostgreSQL dan simpan secret di Key Vault.
- Ganti model sentimen lain (mis. fine-tune IndoBERT di Azure ML) cukup dengan menambah provider di `analyzer.py`.
