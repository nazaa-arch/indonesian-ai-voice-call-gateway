# Changelog

All notable changes to `indonesian-ai-voice-call-gateway` will be documented in this file.

## [1.0.0] - 2026-12-27 (`update`)

### Stable Release
- Promoted to stable `v1.0.0` release.

## [0.1.0] - 2026-12-19

### Added
- Zero-dependency Python 3.10+ core package (`voice_gateway`) for Bahasa Indonesia call screening, intent routing, entity extraction, and WhatsApp-ready call summaries.
- Five-class Bahasa Indonesia call classifier in `voice_gateway.screener`:
  - `penipuan_otp_apk` (OTP phishing, APK undangan/resi scams, fake bank/kurir impersonation)
  - `telemarketing` (KTA/kartu kredit/asuransi/pinjol offers and cold promotions)
  - `pelanggan_komplain` (customer complaints, refund requests, broken orders, service issues)
  - `pesanan_layanan` (service bookings, product orders, delivery/schedule inquiries)
  - `darurat` (urgent emergencies, accidents, security/medical incidents, fraud already occurred)
- Risk scoring (`0-100`), routing queue assignment, AI voice response script, and recommended actions (`blokir`, `screening_ai`, `teruskan_manusia`).
- Structured call summarizer in `voice_gateway.summarizer` with entity extraction (phone numbers, ticket/order IDs, Rupiah amounts, schedules, suspicious links/APK mentions), follow-up action items, and WhatsApp-ready summary output.
- Stdlib HTTP JSON API server (`voice_gateway.server`) with optional `FastAPI` router/app adapter guarded by `try/except`.
- Command-line interface (`voice-gateway` / `python -m voice_gateway`) supporting `screen`, `summarize`, `analyze`, `batch`, and `serve`.
- Next.js App Router dashboard (`src/app/page.tsx`, `src/lib/calls.ts`) for interactive Bahasa Indonesia call screening, risk inspection, and one-click WhatsApp summary copying.
- Sample Indonesian call dataset (`examples/sample_calls.json`) and unit test suite (`tests/`).
