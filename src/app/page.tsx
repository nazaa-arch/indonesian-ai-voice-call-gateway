"use client";

import { useState } from "react";
import {
  analyzeCall,
  analyzeCallLocally,
  SAMPLE_CALLS,
  type CallAnalysis,
  type RecommendedAction,
} from "@/lib/calls";

function actionBadgeClass(action: RecommendedAction): string {
  if (action === "blokir") return "badge badge-danger";
  if (action === "teruskan_manusia") return "badge badge-warning";
  return "badge badge-success";
}

function actionLabel(action: RecommendedAction): string {
  if (action === "blokir") return "Blokir Otomatis";
  if (action === "teruskan_manusia") return "Teruskan ke Manusia";
  return "Screening AI";
}

function riskColor(score: number): string {
  if (score >= 70) return "#ef4444";
  if (score >= 40) return "#f59e0b";
  return "#10b981";
}

export default function HomePage() {
  const initialSample = SAMPLE_CALLS[0];
  const [selectedId, setSelectedId] = useState<string>(initialSample.id);
  const [callerNumber, setCallerNumber] = useState<string>(initialSample.caller_number);
  const [transcript, setTranscript] = useState<string>(initialSample.transcript);
  const [analysis, setAnalysis] = useState<CallAnalysis>(() =>
    analyzeCallLocally(initialSample.transcript, initialSample.caller_number)
  );
  const [engineSource, setEngineSource] = useState<"api" | "local">("local");
  const [loading, setLoading] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);

  async function handleAnalyze(nextTranscript = transcript, nextCaller = callerNumber) {
    if (!nextTranscript.trim()) return;
    setLoading(true);
    try {
      const result = await analyzeCall(nextTranscript, nextCaller);
      setAnalysis(result.data);
      setEngineSource(result.source);
    } finally {
      setLoading(false);
    }
  }

  function handleSelectPreset(sampleId: string) {
    const sample = SAMPLE_CALLS.find((item) => item.id === sampleId);
    if (!sample) return;
    setSelectedId(sample.id);
    setCallerNumber(sample.caller_number);
    setTranscript(sample.transcript);
    void handleAnalyze(sample.transcript, sample.caller_number);
  }

  async function handleCopyWhatsApp() {
    try {
      await navigator.clipboard.writeText(analysis.summary.whatsapp_summary);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  const { screening, summary } = analysis;
  const entityChips = [
    ...summary.entities.order_or_ticket_ids.map((v) => `Ref: ${v}`),
    ...summary.entities.amounts.map((v) => `Nominal: ${v}`),
    ...summary.entities.schedules.map((v) => `Jadwal: ${v}`),
    ...summary.entities.organizations_mentioned.map((v) => `Instansi: ${v}`),
    ...summary.entities.suspicious_links_or_apk.map((v) => `Artefak: ${v}`),
  ];

  return (
    <main className="container">
      <header className="header">
        <div className="header-top">
          <h1 className="title">Indonesian AI Voice-Agent &amp; Call Summary Gateway</h1>
          <span className="pill">
            Engine: {engineSource === "api" ? "Python Gateway API" : "Local TS Fallback"}
          </span>
        </div>
        <p className="subtitle">
          Penyaringan panggilan berbahasa Indonesia untuk deteksi penipuan OTP/APK, telemarketing,
          komplain pelanggan, pesanan layanan, dan darurat — lengkap dengan perutean niat dan
          ringkasan siap kirim WhatsApp.
        </p>
      </header>

      <div className="grid">
        {/* Left column: Input & Presets */}
        <section className="card">
          <h2 className="card-title">1. Simulasi Transkrip Panggilan Masuk</h2>

          <div className="field">
            <label>Pilih Contoh Skenario Bahasa Indonesia</label>
            <div className="preset-row">
              {SAMPLE_CALLS.map((sample) => (
                <button
                  key={sample.id}
                  type="button"
                  className={`preset-btn ${selectedId === sample.id ? "active" : ""}`}
                  onClick={() => handleSelectPreset(sample.id)}
                >
                  {sample.label}
                </button>
              ))}
            </div>
          </div>

          <div className="field">
            <label htmlFor="caller-input">Nomor Penelepon</label>
            <input
              id="caller-input"
              className="input"
              value={callerNumber}
              onChange={(e) => setCallerNumber(e.target.value)}
              placeholder="+62812..."
            />
          </div>

          <div className="field">
            <label htmlFor="transcript-input">Transkrip Percakapan (STT Bahasa Indonesia)</label>
            <textarea
              id="transcript-input"
              className="textarea"
              value={transcript}
              onChange={(e) => setTranscript(e.target.value)}
              placeholder="Tempel transkrip panggilan di sini..."
            />
          </div>

          <button
            type="button"
            className="primary-btn"
            disabled={loading || !transcript.trim()}
            onClick={() => void handleAnalyze()}
          >
            {loading ? "Menganalisis panggilan..." : "Analisis & Saring Panggilan"}
          </button>

          <div className="field">
            <label>Skrip Respon Suara Agen AI</label>
            <div className="meta-box" style={{ fontSize: "0.88rem", color: "#cbd5e1" }}>
              &ldquo;{screening.ai_voice_response}&rdquo;
            </div>
          </div>
        </section>

        {/* Right column: Screening & Summary Output */}
        <section className="card">
          <h2 className="card-title">2. Hasil Penyaringan, Routing &amp; Ringkasan</h2>

          <div className="verdict-banner">
            <div>
              <div className="meta-label">Kategori Terdeteksi</div>
              <div style={{ fontSize: "1.15rem", fontWeight: 700, marginTop: "0.15rem" }}>
                {screening.category_label}
              </div>
              <div style={{ fontSize: "0.8rem", color: "var(--muted)" }}>
                kode: <code>{screening.category}</code> • antrean:{" "}
                <code>{screening.routing_queue}</code>
              </div>
            </div>
            <span className={actionBadgeClass(screening.recommended_action)}>
              {actionLabel(screening.recommended_action)}
            </span>
          </div>

          <div className="field">
            <div className="row-between">
              <label>Skor Risiko / Prioritas</label>
              <span style={{ fontSize: "0.88rem", fontWeight: 700 }}>
                {screening.risk_score} / 100
              </span>
            </div>
            <div className="risk-track">
              <div
                className="risk-fill"
                style={{
                  width: `${screening.risk_score}%`,
                  backgroundColor: riskColor(screening.risk_score),
                }}
              />
            </div>
          </div>

          <div className="meta-grid">
            <div className="meta-box">
              <div className="meta-label">Keyakinan</div>
              <div className="meta-value">{Math.round(screening.confidence * 100)}%</div>
            </div>
            <div className="meta-box">
              <div className="meta-label">Aksi</div>
              <div className="meta-value">{screening.recommended_action}</div>
            </div>
            <div className="meta-box">
              <div className="meta-label">Penelepon</div>
              <div className="meta-value" style={{ fontSize: "0.85rem" }}>
                {screening.caller_number}
              </div>
            </div>
          </div>

          <div className="field">
            <label>Indikator Terdeteksi &amp; Entitas Utama</label>
            <div className="chip-list">
              {screening.matched_indicators.map((ind) => (
                <span key={ind} className="chip">
                  {ind}
                </span>
              ))}
              {entityChips.map((ent) => (
                <span
                  key={ent}
                  className="chip"
                  style={{ borderColor: "rgba(56, 189, 248, 0.45)", color: "#bae6fd" }}
                >
                  {ent}
                </span>
              ))}
            </div>
          </div>

          <div className="field">
            <label>Tindak Lanjut Otomatis</label>
            <ol className="list">
              {summary.follow_up_actions.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ol>
          </div>

          <div className="field">
            <div className="row-between">
              <label>Ringkasan Siap Kirim WhatsApp</label>
              <button type="button" className="secondary-btn" onClick={() => void handleCopyWhatsApp()}>
                {copied ? "Tersalin!" : "Salin Ringkasan"}
              </button>
            </div>
            <div className="wa-box">{summary.whatsapp_summary}</div>
          </div>
        </section>
      </div>
    </main>
  );
}
