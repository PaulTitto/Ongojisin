# Ongojisin — Roadmap Pembeda (Action + Akurasi Indonesia + Ekosistem Microsoft)

**Positioning:** *"Social listening yang paham bahasa Indonesia dan langsung menyiapkan tindakan, di dalam Microsoft Teams."*

## Pilar 1 — Insight → Action (agen dengan persetujuan manusia)

```mermaid
flowchart LR
    A[Post + analisis] --> B[Crisis detector]
    B -->|warning/critical| C[Action planner - Foundry]
    C --> D[(actions: proposed)]
    D --> E[Inbox persetujuan di web / Teams]
    E -->|approve| F[Executor]
    F --> G[Teams / Email / Ticket]
    E -->|reject| H[Audit log]
```

- **Root cause:** tambah *aspect-based sentiment* (harga, layanan, bug, pengiriman…) ke skema analisis, agar laporan menjelaskan *kenapa* sentimen turun beserta bukti post.
- **Action planner:** saat level ≥ warning, LLM (structured output) mengusulkan 1–5 aksi: draf respons publik, eskalasi internal, tiket, brief ke PR. Tiap aksi memuat alasan dan ID post sebagai bukti.
- **Tabel `actions`:** `type`, `status` (proposed → approved/rejected → executed), `payload`, `rationale`, `evidence`, `approved_by`, timestamp.
- **Guardrail:** tidak ada posting publik otomatis; semua eksekusi butuh persetujuan; audit log; draf dicek Azure AI Content Safety.
- **Tahap lanjut:** pindah ke Foundry Agent Service (agen dengan tools) setelah alur dasar stabil.

## Pilar 2 — Akurasi bahasa Indonesia yang bisa dibuktikan

| Komponen | Isi |
|---|---|
| Benchmark | IndoNLU **SmSA** (sentimen) + **EmoT** (emosi) + 500–1.000 post hasil scraping yang kita labeli sendiri (slang, sarkasme, campur kode) |
| Eval harness | `eval/` menjalankan semua provider pada set yang sama: macro-F1, confusion matrix, latensi, biaya per 1.000 post |
| Kandidat | mock (baseline), Azure AI Language, LLM Foundry (beberapa ukuran), **IndoBERTweet fine-tuned** |
| Fine-tuning | IndoBERTweet di Azure ML → managed online endpoint → provider baru `azureml` |
| Routing hemat | model kecil dulu; hanya kasus berkonfidensi rendah naik ke LLM → menghemat kredit |
| Halaman "Model Lab" | tampilkan hasil benchmark di web, jadi klaim akurasi bisa didemokan ke calon pelanggan |

Hasil yang dituju: kalimat seperti *"Akurasi X% vs Azure AI Language Y% pada data Indonesia"*.

## Pilar 5 — Ekosistem Microsoft

| Item | Rencana |
|---|---|
| **Entra ID** | Login MSAL di React, validasi JWT di FastAPI, peran Admin / Analyst. Sekaligus menutup celah "Settings tanpa login". |
| **Teams** | Fase 1: alert + ringkasan lewat Adaptive Card (Workflows webhook). Fase 2: bot (Azure Bot Service) dengan tombol Approve/Reject langsung di Teams. |
| **Power BI** | Data ke Azure Database for PostgreSQL → semantic model + laporan Power BI; opsi embed di web. |
| **Azure native** | PostgreSQL Flexible Server, Key Vault, Application Insights, managed identity (sudah ada di Bicep). |
| **Go-to-market** | Listing di Microsoft Marketplace dan co-sell setelah ada pelanggan pilot. |

## Fase eksekusi

| Fase | Fokus | Hasil |
|---|---|---|
| 0 | Pasang Python & Node, jalankan dan uji versi sekarang | Aplikasi berjalan, bug dasar beres, tes minimal |
| 1 | Fondasi: Entra ID, PostgreSQL, Key Vault | Aman dan tahan restart; siap pilot |
| 2 | Benchmark + eval harness + Model Lab (+ fine-tune) | Angka akurasi sebagai bukti |
| 3 | Action engine + inbox persetujuan + Teams webhook | Demo inti "Insight to Action" |
| 4 | Bot Teams, Power BI, Content Safety, Marketplace-ready | Siap pilot dengan pelanggan |

> [!IMPORTANT]
> Urutan fase 2 sebelum 3 disengaja: angka akurasi memberi kredibilitas, dan aksi yang diusulkan hanya sebaik analisis di bawahnya.

> [!NOTE]
> Untuk Founders Hub, yang dinilai adalah produk, entitas bisnis, dan bukti masalah dari pengguna. Fase 3 (demo end-to-end di Azure + Teams) paling kuat sebagai bahan pengajuan.

## Butuh dari Anda
1. Izin memasang Python dan Node.js (agar saya bisa menjalankan dan menguji kode).
2. Akses ke tenant Microsoft 365 / Teams untuk uji integrasi (atau tenant developer gratis).
3. Target pelanggan pilot (brand, UMKM, pemerintah, kampus) dan beberapa kata kunci nyata untuk data uji.
4. Akun Azure aktif (Students atau Founders Hub) untuk Azure ML dan Foundry.
