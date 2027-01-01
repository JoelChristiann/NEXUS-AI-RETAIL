# PROPOSAL TEKNIS

## NEXUS AI — Retail Marketing Intelligence

**Nama tim:** [ISI NAMA TIM]  
**Anggota:** [ISI NAMA ANGGOTA]  
**Ketua:** [ISI NAMA KETUA]  
**Repository:** [ISI LINK GITHUB/GITLAB]  
**Aplikasi:** [ISI LINK DEPLOYMENT]  
**Video demo:** [ISI LINK VIDEO]

---

## 1. Ringkasan Eksekutif

NEXUS AI adalah platform retail intelligence untuk membantu UMKM mengambil keputusan pemasaran berdasarkan data penjualan, produk, stok, dan approval operasional. Platform ini mengubah data transaksi menjadi insight, strategi campaign, konten per channel, monitoring harian, dan evaluasi bulanan.

NEXUS AI dirancang dengan pendekatan multi-agent. Setiap agent memiliki fokus dan izin tool yang berbeda: analisis data, penyusunan insight, strategi pemasaran, pembuatan konten, dan verifikasi. Orchestrator mengatur dependensi pekerjaan, beberapa agent independen dapat berjalan paralel, dan hasil yang berisiko tetap membutuhkan persetujuan manusia melalui Approval Center.

Keunggulan utama NEXUS AI adalah kombinasi antara data deterministik dan AI generatif. Angka bisnis dihitung dari database atau Pandas, sedangkan Gemini digunakan untuk membantu narasi dan ide. Jika layanan AI gagal, sistem tetap menghasilkan jawaban lokal dari data yang sama sehingga demo dan operasi tidak berhenti.

## 2. Latar Belakang Masalah

UMKM retail sering memiliki data transaksi, katalog produk, dan informasi stok, tetapi belum memiliki alat yang mudah digunakan untuk mengubah data tersebut menjadi keputusan. Beberapa masalah yang umum terjadi adalah:

1. Pemilik usaha harus membaca data secara manual.
2. Revenue, stok, dan produk terlaris tidak selalu dianalisis bersama.
3. Strategi marketing dibuat berdasarkan intuisi tanpa verifikasi angka.
4. Konten campaign tidak selalu konsisten dengan data penjualan.
5. Tindakan seperti diskon atau restock dapat menimbulkan risiko jika dilakukan tanpa persetujuan.

NEXUS AI menjawab masalah tersebut melalui satu workspace yang menghubungkan data, analisis, agent, verifikasi, monitoring, dan human approval.

## 3. Tujuan dan Sasaran

Tujuan NEXUS AI adalah menyediakan asisten keputusan retail yang:

- membaca data bisnis milik user secara aman;
- memfilter transaksi berdasarkan periode, produk, dan kategori;
- membuat snapshot penjualan harian;
- menyusun evaluasi bulanan;
- membantu menghasilkan strategi dan konten marketing;
- memverifikasi angka dan klaim sebelum campaign digunakan;
- menjaga manusia tetap menjadi pengambil keputusan akhir untuk tindakan berisiko.

Sasaran pengguna utama adalah pemilik dan pengelola UMKM retail yang membutuhkan analisis bisnis praktis tanpa harus membangun pipeline data sendiri.

## 4. Solusi yang Ditawarkan

Alur utama platform adalah:

```text
Database penjualan, produk, stok
              ↓
Filter dan analisis deterministik
              ↓
Orchestrator memilih rencana kerja
              ↓
Agent bekerja sesuai fokus dan dependensi
              ↓
Verification Agent memeriksa hasil
              ↓
Approval manusia untuk tindakan berisiko
              ↓
Campaign, monitoring, dan evaluasi
```

Pengguna dapat memasukkan data melalui upload CSV/XLSX atau data operasional yang sudah tersimpan di database. Data yang diberikan ke agent disaring dan diringkas terlebih dahulu. Model AI tidak menerima seluruh database mentah secara sembarangan.

## 5. Arsitektur Teknis

### 5.1 Frontend

Frontend dibangun dengan React, TypeScript, dan Vite. Modul utama meliputi:

- Dashboard;
- AI Workspace;
- Data & Produk;
- Agent Center;
- Campaign Studio;
- Daily Monitor;
- Monthly Review;
- Approval Center;
- Activity Logs;
- Settings.

Frontend berkomunikasi dengan backend melalui REST API dan menyimpan token sesi secara lokal di browser.

### 5.2 Backend

Backend dibangun dengan FastAPI dan SQLAlchemy. Komponen utama meliputi:

- autentikasi JWT;
- isolasi data berdasarkan `owner_id`;
- validasi dataset dengan Pandas;
- registry agent dan allowlist tool;
- workflow engine;
- monitoring service;
- scheduler monitoring;
- approval service;
- activity log;
- ekspor JSON/CSV.

SQLite digunakan untuk pengembangan lokal. PostgreSQL didukung melalui konfigurasi database dan migrasi Alembic.

### 5.3 Database

Entitas utama platform terdiri dari:

- `users`;
- `products`;
- `sales`;
- `datasets`;
- `campaigns`;
- `workflows`;
- `agent_runs`;
- `agent_messages`;
- `tool_executions`;
- `approvals`;
- `activity_logs`;
- `daily_sales_snapshots`;
- `monthly_evaluations`.

## 6. Desain Multi-Agent

### Orchestrator

Orchestrator membaca tujuan campaign, memilih agent yang relevan, membuat plan, menentukan dependensi, serta mencatat keputusan ke dalam workflow context.

### Data Agent

Data Agent menghitung revenue, transaksi, unit terjual, produk teratas, dan tren. Semua angka berasal dari data terstruktur, bukan tebakan model bahasa.

### Insight Agent

Insight Agent menyusun temuan dari hasil Data Agent, termasuk periode terbaik, periode terlemah, kontribusi produk, dan caveat analisis.

### Marketing Strategist

Marketing Strategist menyusun target campaign, judul strategi, pesan utama, dan positioning berdasarkan brief analisis.

### Content Agent

Content Agent membuat headline, caption, CTA, konten per channel, dan kalender konten.

### Verification Agent

Verification Agent mencocokkan angka, channel, nama produk, field kosong, dan klaim yang tidak didukung. Jika hasil tidak valid, agent dapat mengirim pesan `needs_revision` kepada Content Agent.

### Human Approval

Agent tidak dapat mengubah harga, stok, transaksi, atau menjalankan ekspor secara langsung. Workflow berhenti di Approval Center sampai manusia menyetujui atau menolak tindakan tersebut.

## 7. Monitoring dan Evaluasi

NEXUS AI menyediakan filter transaksi berdasarkan tanggal, produk, kategori, dan status transaksi. Ringkasan yang telah difilter dapat disimpan sebagai snapshot harian.

Daily Monitor menampilkan:

- revenue harian;
- transaksi;
- unit terjual;
- produk teratas;
- estimasi profit berdasarkan harga modal.

Monthly Review menampilkan:

- revenue per bulan;
- jumlah transaksi tahunan;
- bulan terbaik;
- grafik tren Januari–Desember.

Scheduler dapat diaktifkan melalui konfigurasi `MONITORING_SCHEDULER_ENABLED=true`. Pada tanggal pertama setiap bulan, sistem dapat membuat evaluasi bulan sebelumnya.

## 8. Keamanan dan Reliability

NEXUS AI menerapkan beberapa pengamanan:

- setiap data difilter berdasarkan pemilik akun;
- agent memiliki allowlist tool;
- data bisnis tidak diubah oleh agent chat;
- approval wajib untuk tindakan berisiko;
- payload approval memiliki hash untuk mendeteksi perubahan;
- activity log menyimpan jejak aktivitas;
- request Gemini memiliki timeout dan retry;
- respons Gemini yang terpotong ditolak;
- fallback lokal menggunakan data database yang sama.

Dengan desain ini, Gemini berfungsi sebagai pembantu narasi, bukan satu-satunya sumber kebenaran angka bisnis.

## 9. Skenario Demo

Skenario demo yang disarankan:

1. Login atau buat akun.
2. Klik **Muat data contoh**.
3. Klik **Muat sample 12 bulan**.
4. Buka **Daily Monitor** dan ambil snapshot tanggal yang memiliki transaksi.
5. Buka **Monthly Review** dan tunjukkan tren revenue tahunan.
6. Buka **Agent Center** dan tanyakan produk yang perlu diisi ulang.
7. Buka AI Workspace, upload dan validasi dataset.
8. Jalankan workflow campaign.
9. Tunjukkan Data Agent, Insight Agent, Strategist, Content Agent, dan Verification Agent.
10. Tunjukkan komunikasi antar-agent dan Approval Center.

Durasi demo yang disarankan adalah 2–3 menit dengan fokus pada satu masalah bisnis dan satu alur keputusan.

## 10. Dampak dan Pengembangan Lanjutan

NEXUS AI membantu UMKM mengurangi waktu analisis manual, meningkatkan konsistensi campaign, dan membuat keputusan lebih dapat ditelusuri. Platform juga menyediakan fondasi untuk integrasi sumber data eksternal, scheduler produksi, profit margin yang lebih lengkap, dan rekomendasi campaign berbasis hasil aktual.

Pengembangan berikutnya meliputi integrasi database penjualan langsung ke seluruh workflow campaign, profit analysis pada seluruh evaluasi bulanan, scheduler produksi yang lebih kuat, serta deployment publik yang siap digunakan juri.

## Lampiran: Informasi Teknis

- Backend test: 54 test berhasil.
- Frontend test: 13 test berhasil.
- Frontend production build: berhasil.
- API documentation: `/docs`.
- Health check: `/health`.
- Database default: SQLite.
- AI provider: Gemini dengan fallback lokal.
