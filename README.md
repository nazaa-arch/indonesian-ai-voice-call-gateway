# Indonesian AI Voice-Agent & Call Summary Gateway

[![CI](https://github.com/mnazafirmansyah/indonesian-ai-voice-call-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/mnazafirmansyah/indonesian-ai-voice-call-gateway/actions/workflows/ci.yml)
[![Update](https://img.shields.io/badge/Update-2026--12--19-2563eb.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-16a34a.svg)](LICENSE)

Purwarupa agen suara berbahasa Indonesia (*Indonesian AI Voice-Agent & Call Summary Gateway*) untuk penyaringan panggilan otomatis (**penipuan OTP/APK**, **telemarketing**, **komplain pelanggan**, **pesanan layanan**, dan **darurat**), perutean niat (*intent routing*), serta pembuatan ringkasan tindak lanjut siap kirim ke WhatsApp.

Inti Python (`voice_gateway/`) dibangun **100% menggunakan Python 3.10+ standard library** (tanpa dependensi eksternal runtime), dilengkapi adaptor opsional **FastAPI** serta antarmuka **Next.js App Router (TypeScript)** untuk simulasi dan pemantauan panggilan secara langsung.

---

## Arsitektur Penyaringan & Ringkasan Panggilan

```text
Transkrip Panggilan (Bahasa Indonesia / STT)
        │
        ▼
┌────────────────────────────────────────────────────────┐
│ 1. Call Screener (voice_gateway/screener.py)           │
│    • Normalisasi teks & deteksi pola khas Indonesia    │
│    • Klasifikasi 5 kategori utama:                     │
│      - penipuan_otp_apk  -> skor risiko tinggi (blokir)│
│      - telemarketing     -> skor sedang (screening_ai) │
│      - pelanggan_komplain-> eskalasi CS (teruskan)     │
│      - pesanan_layanan   -> booking/sales (screening)  │
│      - darurat           -> prioritas kritis (teruskan)│
│    • Menentukan aksi: blokir | screening_ai | teruskan │
└───────────────────────────┬────────────────────────────┘
                            │
                            ▼
┌────────────────────────────────────────────────────────┐
│ 2. Call Summarizer (voice_gateway/summarizer.py)       │
│    • Ekstraksi niat penelepon (caller intent)          │
│    • Ekstraksi entitas: nomor telepon, ID order/tiket, │
│      nominal Rupiah, jadwal, tautan/file APK           │
│    • Daftar tindak lanjut (follow-up action items)     │
│    • Ringkasan siap kirim WhatsApp                     │
└───────────────────────────┬────────────────────────────┘
                            │
              ┌─────────────┴─────────────┐
              ▼                           ▼
   CLI & Stdlib HTTP / FastAPI     Next.js App Router UI
   (POST /v1/analyze, /v1/screen)  (Dashboard & Simulator)
```

---

## Kategori Panggilan & Kebijakan Aksi

| Kategori | Deskripsi | Aksi Rekomendasi | Antrean Routing |
| :--- | :--- | :--- | :--- |
| `penipuan_otp_apk` | Permintaan kode OTP/PIN, file `.apk` undangan/resi palsu, penyamaran bank/kurir | `blokir` | `security_blacklist` |
| `telemarketing` | Penawaran KTA, kartu kredit, pinjaman, asuransi, atau promo massal | `screening_ai` | `ai_voicemail_promo` |
| `pelanggan_komplain` | Keluhan barang rusak, paket terlambat, tagihan salah, permintaan refund | `teruskan_manusia` | `cs_priority_queue` |
| `pesanan_layanan` | Pemesanan jasa/produk, cek ketersediaan, jadwal teknisi atau pengiriman | `screening_ai` / `teruskan_manusia` | `sales_booking_desk` |
| `darurat` | Kecelakaan, kebakaran, medis, ancaman keamanan, atau saldo sudah dibobol | `teruskan_manusia` | `emergency_hotline` |

---

## Mulai Cepat (Python CLI & Server)

Tidak perlu `pip install` untuk menjalankan modul inti dan pengujian:

```bash
# Jalankan seluruh unit test
python -m unittest discover -s tests -v

# Analisis satu transkrip panggilan (JSON)
python -m voice_gateway analyze \
  --caller "+6281299988877" \
  --text "Halo Pak, ini dari kurir ekspedisi, paket tertahan, tolong instal file resi.apk dan kirim kode OTP 6 digit ya."

# Cetak ringkasan siap kirim WhatsApp
python -m voice_gateway analyze \
  --caller "+6281122334455" \
  --text "Siang Mbak, pesanan #INV-2026-4412 saya baru sampai tapi layarnya retak. Minta refund Rp 1.250.000 hari ini." \
  --format whatsapp

# Proses batch dari contoh dataset
python -m voice_gateway batch --file examples/sample_calls.json

# Jalankan HTTP API gateway (stdlib, port 8000)
python -m voice_gateway serve --host 127.0.0.1 --port 8000
```

Jika ingin menginstal entry-point `voice-gateway` secara lokal:

```bash
pip install -e .
voice-gateway screen --text "Halo Kak, mau booking servis AC 2 unit untuk besok jam 10 pagi di Kemang."
```

### Endpoint HTTP API

- `GET /health` — Pemeriksaan status layanan.
- `POST /v1/screen` — Klasifikasi risiko, kategori, dan aksi rekomendasi dari transkrip.
- `POST /v1/analyze` — Penyaringan + ekstraksi entitas + tindak lanjut + ringkasan WhatsApp.
- `POST /v1/batch` — Analisis beberapa panggilan sekaligus (`{"calls": [...]}`).

Adaptor **FastAPI** juga tersedia di `voice_gateway.server.create_fastapi_app()` (opsional, membutuhkan `pip install -e ".[fastapi]"`).

---

## Antarmuka Next.js App Router (TypeScript)

Dashboard web tersedia di root repositori (`src/app/page.tsx`) untuk menguji transkrip panggilan Bahasa Indonesia, memvisualisasikan skor risiko, melihat entitas terekstrak, serta menyalin ringkasan WhatsApp.

```bash
npm install
npm run dev
```

Secara bawaan, UI menggunakan mesin analisis lokal TypeScript (`src/lib/calls.ts`) yang selaras dengan logika Python sehingga langsung berjalan tanpa backend. Untuk menghubungkannya ke server Python gateway:

```bash
NEXT_PUBLIC_GATEWAY_URL=http://127.0.0.1:8000 npm run dev
```

---

## Struktur Repositori

```text
indonesian-ai-voice-call-gateway/
├── voice_gateway/
│   ├── __init__.py
│   ├── __main__.py
│   ├── screener.py       # Klasifikasi panggilan Bahasa Indonesia, skor risiko, & routing
│   ├── summarizer.py     # Ekstraksi intent, entitas, tindak lanjut, & ringkasan WhatsApp
│   ├── server.py         # Stdlib HTTP API + adaptor opsional FastAPI
│   └── cli.py            # CLI: screen, summarize, analyze, batch, serve
├── examples/
│   └── sample_calls.json # Contoh transkrip panggilan lintas 5 kategori
├── src/
│   ├── app/
│   │   ├── layout.tsx
│   │   ├── page.tsx
│   │   └── globals.css
│   └── lib/
│       └── calls.ts      # Tipe, dataset contoh, klien API, & fallback screener TS
├── tests/
│   ├── __init__.py
│   ├── test_screener_and_summarizer.py
│   └── test_cli_and_server.py
├── .github/workflows/ci.yml
├── pyproject.toml
├── package.json
├── tsconfig.json
├── next.config.mjs
├── CHANGELOG.md
├── LICENSE
└── README.md
```

---

## Lisensi

Dirilis di bawah lisensi [MIT](LICENSE) © 2026 Muhammad Naza Firmansyah.
