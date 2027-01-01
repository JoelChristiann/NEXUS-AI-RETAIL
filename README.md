# NEXUS AI — Retail Marketing Intelligence

Aplikasi web full-stack untuk UMKM retail: unggah data penjualan, validasi, analisis dengan Pandas, lalu susun strategi kampanye pemasaran dengan bantuan Gemini.

## Fitur yang sudah berjalan

- **Autentikasi**: daftar dan masuk dengan email + password (hash PBKDF2, sesi JWT).
- **Isolasi data**: setiap dataset dan kampanye hanya bisa diakses oleh akun pemiliknya.
- **Upload CSV/XLSX** dengan batas ukuran file dan penyimpanan dengan nama UUID.
- **Pemetaan kolom otomatis** dan preview dataset.
- **Validasi data**: tanggal, nama produk, quantity, serta total/harga satuan.
- **Analisis Pandas**: total revenue, units sold, jumlah transaksi, produk teratas, dan tren bulanan.
- **Campaign Studio**: membuat strategi, konten per channel, dan kalender 4 minggu dari hasil analisis.
- **Gemini dengan fallback**: jika `GEMINI_API_KEY` kosong atau panggilan gagal, sistem memakai template deterministik.
- **Verifikasi strategi**: setiap angka di teks AI dicocokkan dengan hasil analisis; channel yang diminta dan field kosong juga diperiksa.
- **CRUD**: dataset (ubah nama dan hapus), katalog produk (tambah, ubah, hapus, cari), dan kampanye (hapus).
- **Settings**: ubah nama lengkap, nama workspace, dan password.
- **Status database**: header menampilkan status API dan database, diperbarui setiap 30 detik.
- **Multi-agent workflow**: Orchestrator, Data, Insight, Strategist, Content, dan Verification Agent dengan dependency planning, parallel execution, shared context, pesan antar-agent, dan revision loop.
- **Monitoring database**: filter transaksi, snapshot harian, evaluasi bulanan, Daily Monitor, dan Monthly Review.
- **Profit readiness**: katalog produk mendukung harga jual dan harga modal.
- **Test otomatis**: test backend dengan pytest dan test frontend dengan Vitest + React Testing Library.

**Batasan saat ini**: scheduler tersedia tetapi harus diaktifkan melalui `MONITORING_SCHEDULER_ENABLED=true`. Profit margin saat ini tersedia pada snapshot monitoring; integrasi ke seluruh rekomendasi campaign masih bertahap.

## Struktur repository

```text
nexus-ai/
├── frontend/                       # React + TypeScript + Vite
│   └── src/
│       ├── pages/AuthPage.tsx      # Login dan daftar
│       ├── pages/CampaignStudio.tsx
│       ├── pages/DailyMonitor.tsx
│       ├── pages/MonthlyReview.tsx
│       ├── services/api.ts         # Client API + penyimpanan token
│       ├── types/api.ts            # Tipe request/response
│       ├── App.tsx                 # Layout, dashboard, workspace
│       └── styles.css              # Design system
├── backend/                        # FastAPI
│   ├── app/
│   │   ├── api/deps.py             # Dependency autentikasi
│   │   ├── api/v1/                 # auth, datasets, campaigns
│   │   ├── core/                   # Konfigurasi dan database
│   │   ├── models/                 # User, Dataset, Campaign
│   │   ├── schemas/                # Pydantic schemas
│   │   └── services/               # Pandas, auth, dan campaign service
│   ├── tests/                      # pytest
│   ├── requirements.txt
│   └── run.py
├── sample_data/sample_sales.csv
└── README.md
```

## Prasyarat

- Python 3.10 atau lebih baru.
- Node.js 20 atau lebih baru dan npm.

## 1. Menjalankan backend

```bash
cd nexus-ai/backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env               # Isi nilai sesuai kebutuhan (lihat bagian 4)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Periksa:

- Health check: http://localhost:8000/health
- Dokumentasi API (Swagger): http://localhost:8000/docs

Database SQLite `nexus.db` dibuat otomatis di folder `backend`.

> **Catatan upgrade:** jika Anda memiliki `nexus.db` dari versi sebelumnya, hapus file tersebut sekali. Versi ini menambahkan tabel pengguna dan kolom pemilik dataset, dan SQLite tidak otomatis melakukan migrasi.

## 2. Menjalankan frontend

```bash
cd nexus-ai/frontend
npm install
npm run dev
```

Buka http://localhost:5173. Frontend membaca `VITE_API_URL` (default `http://localhost:8000/api/v1`).

## 3. Alur uji end-to-end

1. Jalankan backend dan frontend.
2. Klik **Daftar sekarang**, buat akun, lalu masuk otomatis.
3. Dari Dashboard, klik **Muat data contoh** dan **Muat sample 12 bulan**.
4. Buka **Daily Monitor** untuk mencoba snapshot tanggal tertentu.
5. Buka **Monthly Review** untuk melihat grafik revenue Januari–Desember.
6. Untuk workflow campaign, buka **AI Workspace**, unggah `sample_data/sample_sales.csv`, lalu klik **Validate & analyze**.
7. Buka **Agent Center**, isi tujuan dan channel, lalu jalankan workflow. Periksa plan, agent runs, parallel groups, pesan antar-agent, verification, dan Approval Center.

Menjalankan test backend:

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Backend juga diuji terhadap PostgreSQL. Database uji akan dikosongkan dan dimigrasi ulang, jadi gunakan database khusus untuk tes:

```bash
TEST_DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/nexus_test python -m pytest -q
```

Frontend (Vitest + React Testing Library):

```bash
cd ../frontend
npm test
```

Pada Windows, jika Python global tidak tersedia tetapi virtual environment sudah ada:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Jika `.venv` menunjuk ke instalasi Python yang sudah dihapus, buat ulang `.venv` setelah memasang Python 3.10+.

## 4. Konfigurasi (`backend/.env`)

| Variabel | Default | Keterangan |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./nexus.db` | SQLite untuk pengembangan. PostgreSQL: `postgresql+psycopg://user:pass@localhost:5432/nexus_dev` (lalu jalankan `alembic upgrade head`) |
| `CORS_ORIGINS` | `http://localhost:5173` | Daftar origin frontend, dipisah koma |
| `MAX_UPLOAD_MB` | `10` | Batas ukuran upload |
| `UPLOAD_DIR` | `./storage/uploads` | Folder penyimpanan file |
| `JWT_SECRET` | nilai dev | **Wajib diganti** dengan string acak panjang |
| `JWT_EXPIRE_MINUTES` | `720` | Masa berlaku sesi |
| `GEMINI_API_KEY` | kosong | Kosong = memakai template fallback |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Ganti dengan model yang tersedia di akun Anda |
| `GEMINI_TIMEOUT_SECONDS` | `30` | Batas waktu panggilan Gemini |
| `GEMINI_MAX_OUTPUT_TOKENS` | `3072` | Batas panjang respons Gemini |
| `GEMINI_RETRIES` | `2` | Percobaan ulang untuk timeout, rate limit, dan error server |
| `MONITORING_SCHEDULER_ENABLED` | `false` | Aktifkan snapshot harian dan evaluasi bulanan otomatis |
| `MONITORING_INTERVAL_SECONDS` | `3600` | Interval pengecekan scheduler |
| `APP_ENV` | `development` | Jika `production`, server menolak start tanpa `JWT_SECRET` |

Dapatkan API key Gemini dari Google AI Studio. Simpan key hanya di `backend/.env` dan jangan commit file tersebut.

## 5. Endpoint

| Method | Endpoint | Auth | Fungsi |
|---|---|---|---|
| GET | `/health` | — | Health check termasuk status database |
| POST | `/api/v1/auth/register` | — | Daftar akun |
| POST | `/api/v1/auth/login` | — | Masuk, mengembalikan JWT |
| GET | `/api/v1/me` | ✔ | Profil pengguna |
| PATCH | `/api/v1/me` | ✔ | Ubah nama dan nama workspace |
| POST | `/api/v1/me/password` | ✔ | Ganti password |
| GET | `/api/v1/datasets` | ✔ | Daftar dataset milik pengguna |
| POST | `/api/v1/datasets/upload` | ✔ | Upload CSV/XLSX |
| GET | `/api/v1/datasets/{id}` | ✔ | Detail dan preview |
| PATCH | `/api/v1/datasets/{id}` | ✔ | Ubah nama dataset |
| DELETE | `/api/v1/datasets/{id}` | ✔ | Hapus dataset dan file-nya |
| POST | `/api/v1/datasets/{id}/validate` | ✔ | Validasi dan simpan mapping |
| POST | `/api/v1/datasets/{id}/analytics` | ✔ | Analisis Pandas |
| POST | `/api/v1/campaigns` | ✔ | Buat kampanye dari dataset tervalidasi |
| GET | `/api/v1/campaigns` | ✔ | Riwayat kampanye |
| GET | `/api/v1/campaigns/{id}` | ✔ | Detail kampanye dan hasil verifikasi |
| DELETE | `/api/v1/campaigns/{id}` | ✔ | Hapus kampanye |
| GET | `/api/v1/products?q=` | ✔ | Daftar produk (pencarian opsional) |
| POST | `/api/v1/products` | ✔ | Tambah produk |
| GET / PATCH / DELETE | `/api/v1/products/{id}` | ✔ | Detail, ubah, dan hapus produk |

Endpoint bertanda ✔ membutuhkan header `Authorization: Bearer <token>`.

## 6. Alur data dan keamanan AI

```text
Upload → validasi → analisis Pandas (angka deterministik)
                         └── ringkasan (brief) ──► Gemini (narasi JSON)
                                                      └── normalisasi + verifikasi angka
                                                             └── strategi tersimpan + ditampilkan
```

Prinsip yang diterapkan:

- Angka tidak dibuat oleh LLM. Gemini menerima ringkasan hasil Pandas dan diminta hanya memakai angka tersebut.
- Verifikasi memeriksa setiap angka di teks (minimal dua digit) terhadap data. Angka yang tidak cocok ditandai **Perlu ditinjau**.
- Respons Gemini yang rusak, tidak lengkap, atau melewatkan channel akan ditolak dan diganti template fallback. Alasannya dicatat di `generator_notes`.
- API key hanya dibaca di backend dan tidak pernah dikirim ke frontend.
- Dataset dan kampanye dipisahkan per akun. Akses ke data milik akun lain mengembalikan 404.

## 7. Batasan untuk demo lokal

- Token disimpan di `localStorage` browser. Cukup untuk demo; untuk produksi gunakan cookie `HttpOnly`.
- Tidak ada rate limiting. Setiap pembuatan kampanye memanggil Gemini, jadi perhatikan kuota.
- File upload disimpan di disk lokal, belum ada pemindaian malware dan kebijakan retensi.
- SQLite cocok untuk satu pengguna atau demo. Untuk multi-user, gunakan PostgreSQL dan jalankan migrasi (Alembic) sebelum mengubah skema.

## 8. Langkah berikutnya

1. Workspace sebagai entitas terpisah (saat ini satu akun = satu workspace).
2. Workflow dan agent run persistence (Agent Center).
3. Approval Center dengan payload hash, expiry, dan enforcement di backend.
4. Audit log dan ekspor kampanye (PDF/CSV).
5. Migrasi database (Alembic), rate limiting, dan deployment.

## Modul operasional (v0.4.0)

Bagian ini berasal dari notebook Colab `Backend.ipynb`, lalu dipindahkan ke backend utama dengan data yang terpisah per akun.

| Fitur | Endpoint | Catatan |
|---|---|---|
| Ringkasan dashboard | `GET /api/v1/dashboard` | Total revenue, transaksi, produk, stok perlu diisi ulang, approval menunggu |
| Katalog produk | `/api/v1/products` | Ditambah `stock`, `reorder_level`, dan `status` |
| Penjualan (baca saja) | `GET /api/v1/sales` | Tidak ada endpoint untuk mengubah transaksi |
| Approval | `GET/POST /api/v1/approvals`, `POST /{id}/approve`, `POST /{id}/reject` | Keputusan hanya berlaku untuk status `pending` |
| Log aktivitas | `GET /api/v1/activity` | Mencatat tanya agent, pengajuan, dan keputusan approval |
| NEXUS Business Agent | `POST /api/v1/agent/chat` | Membaca data bisnis lalu menjawab; memakai Gemini jika `GEMINI_API_KEY` diisi |
| Data contoh | `POST /api/v1/demo/seed` | 5 produk, 9 transaksi, 2 approval; ditolak jika akun sudah punya produk |
| Sample monitoring tahunan | `POST /api/v1/demo/seed-year` | Menambahkan transaksi contoh untuk setiap bulan 2026 |
| Filter transaksi | `GET /api/v1/monitoring/filtered-summary` | Filter periode, produk, dan kategori sebelum analisis |
| Snapshot harian | `POST /api/v1/monitoring/daily-snapshot` | Menyimpan ringkasan transaksi selesai untuk tanggal tertentu |
| Evaluasi bulanan | `POST /api/v1/monitoring/monthly-evaluation` | Menyimpan ringkasan evaluasi satu bulan |

### Perilaku agent

- Agent hanya membaca data. Harga, stok, dan transaksi tidak berubah lewat agent.
- Identitas pengguna diambil dari token, bukan dari body permintaan.
- Jika Gemini tidak dapat dipanggil (kunci kosong, jaringan, kuota, model tidak tersedia, atau respons terpotong), jawaban disusun dari data yang sama dan diberi tanda `generator: local`.

### Konfigurasi Gemini

Isi `backend/.env`:

```
GEMINI_API_KEY=isi-kunci-anda
GEMINI_MODEL=gemini-3.5-flash-lite
```

Jangan membagikan `backend/.env` atau kunci API ke orang lain. Jika kunci pernah terlihat di chat, sumber lain, atau repositori, buat ulang kunci di Google AI Studio.

### Migrasi database

Ada dua jalur, dibedakan menurut database:

- **SQLite (pengembangan lokal).** Tabel dibuat otomatis saat backend start. Database lama di-upgrade otomatis (kolom `products.stock`, `products.reorder_level`, `products.status`, dan kolom approval/workflow ditambahkan).
- **PostgreSQL (dan produksi).** Skema hanya dibuat lewat Alembic. Jalankan ini sebelum backend start:

```bash
cd backend
export DATABASE_URL=postgresql+psycopg://postgres@localhost:5432/nexus_dev
alembic upgrade head      # membuat tabel dan menerapkan migrasi
alembic check             # memastikan model dan migrasi sudah sinkron
alembic downgrade -1      # kembali satu revisi jika diperlukan
```

Riwayat migrasi di `backend/migrations/versions/`:

| Revisi | Isi |
|---|---|
| `e90816c18776` | Baseline skema awal (users, datasets, products, sales, campaigns, approvals, activity_logs, workflows, agent_runs, tool_executions) |
| `6147accd994f` | `products.unit_price` dan `sales.total` dari `FLOAT` ke `NUMERIC(18,2)`. API tetap mengembalikan angka |

Menjalankan `backend` pada PostgreSQL tanpa `alembic upgrade head` lebih dulu akan gagal dengan sengaja, karena tabel tidak dibuat otomatis.

## Workflow multi-agent (v0.5.0)

Mengikuti dokumen H-1 bagian 4–5 dan 8. Backend memegang state machine, izin tool, dan kontrol approval. Frontend hanya menampilkan status.

### Alur

```
CREATED → QUEUED → PLANNING → RUNNING → VERIFYING → AWAITING_APPROVAL
         → APPROVED → EXECUTING → COMPLETED
         (atau REJECTED / EXPIRED / CANCELLED / FAILED)
```

1. `POST /api/v1/workflows` menerima `dataset_id`, `goal`, dan `channels`.
2. Orchestrator membuat rencana dengan dependensi antaragen.
3. Agent berurutan: `data_agent` → `insight_agent` → `strategist` → `content_agent` → `verification_agent`. (Di v0.5.0 keduanya masih satu agent `campaign_writer`; sejak v0.6.0 dipisah.)
4. Workflow berhenti di `AWAITING_APPROVAL`. Approval `export_campaign` dibuat otomatis dengan payload terikat hash.
5. Pengguna menyetujui atau menolak di `/approvals`. Lalu `POST /approvals/{id}/execute` menjalankan ekspor.

### Endpoint baru

| Endpoint | Fungsi |
|---|---|
| `POST /api/v1/workflows` | Jalankan workflow dengan cabang agent independen secara paralel |
| `GET /api/v1/workflows`, `GET /api/v1/workflows/{id}` | Riwayat dan detail: plan, jejak agent, tool calls |
| `POST /api/v1/workflows/{id}/cancel` | Batalkan sebelum eksekusi; approval yang menunggu ikut dibatalkan |
| `GET /api/v1/agents` | Registry agent dan tool yang diizinkan |
| `POST /api/v1/approvals/{id}/execute` | Ekspor JSON/CSV setelah approval. Idempoten |

### Aturan yang ditegakkan backend

- **Allowlist tool.** Agent hanya boleh memanggil tool yang tercantum di `app/agents/registry.py`. Setiap pemanggilan tercatat di `tool_executions`.
- **Angka dari Pandas.** Model bahasa tidak menghitung angka. Angka yang tidak ada di analisis ditandai `error` oleh verifier.
- **Verifier dengan severity.** Temuan `error` (angka tidak cocok, channel hilang, bagian kosong) membuat status `fail`. Temuan `warning` (nama produk di luar analisis, klaim tanpa dasar seperti "terbaik nomor 1") ditampilkan untuk ditinjau.
- **Approval terikat payload.** Payload disimpan dengan `payload_hash`. Jika payload berubah, approval tidak bisa diberikan. Jika konten kampanye berubah setelah disetujui, eksekusi ditolak.
- **Kedaluwarsa.** Approval berlaku `APPROVAL_TTL_HOURS` (default 24 jam). Approval yang kedaluwarsa tidak bisa diputuskan maupun dieksekusi.
- **Eksekusi hanya setelah approval.** Approval yang ditolak, belum diputuskan, atau dibatalkan tidak menjalankan apa pun.
- **Fallback stabil.** Request Gemini memiliki timeout, retry untuk error transient, validasi respons parsial, dan fallback deterministik berbasis database.
- **Idempotensi.** Kunci `approval:{id}:execute` unik. Permintaan kedua mengembalikan hasil yang sudah ada (`idempotent: true`) dan tidak menulis ulang.
- **Audit.** Setiap aktivitas workflow membawa `workflow_id`, `correlation_id`, dan `target_id`. Endpoint `GET /api/v1/activity` dapat difilter dengan `workflow_id`.

## Versi 0.6.0

- **Strategist dan Content Agent dipisah.** Masing-masing memanggil Gemini dengan prompt sendiri (`PERAN: STRATEGIST.` dan `PERAN: CONTENT AGENT.`). Jika salah satu gagal, bagiannya memakai fallback dan `generator` bernilai `mixed`.
- **Frontend diuji.** `npm test` menjalankan 13 tes: penanganan token dan 401, formulir workflow, tombol ekspor (hanya untuk approval yang disetujui dan utuh), dan halaman masuk.
- **PostgreSQL dan Alembic.** Lihat bagian "Migrasi database". Tes backend lulus 54/54 di SQLite dan di PostgreSQL 16.
- **Harga memakai `NUMERIC(18,2)`** di PostgreSQL.

### Yang belum sesuai dokumen

- **Workflow berjalan sinkron**, tanpa antrean dan tanpa SSE. Dokumen mengizinkan ini untuk MVP.
- **Belum ada `PATCH` untuk draft kampanye** dan belum ada loop revisi otomatis dari verifier.
- **Ekspor hanya JSON dan CSV.** PDF belum tersedia.
- **Approver belum berbasis peran.** Setiap pemilik akun dapat menyetujui.
- **Panggilan Gemini belum diuji langsung** di lingkungan pengembangan. Jalur fallback sudah diuji.
