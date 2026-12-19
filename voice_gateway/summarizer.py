"""Call intent, entity extraction, follow-up action items, and WhatsApp summary generator."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

from .screener import (
    ACTION_BLOCK,
    ACTION_ESCALATE_HUMAN,
    ScreeningResult,
    screen_call,
)

_PHONE_PATTERN = re.compile(r"(?:\+62|62|0)8[1-9][0-9\- ]{7,12}\b")
_TICKET_OR_ORDER_PATTERN = re.compile(
    r"(?:#?[A-Z]{2,5}[-/]\d{2,4}[-/]?\d{2,6}|\b(?:INV|ORD|TKT|RESI|PO)[-_#]?\d{3,10}\b)",
    flags=re.IGNORECASE,
)
_RUPIAH_PATTERN = re.compile(
    r"\b(?:rp\.?\s?\d[\d.,]*(?:\s?(?:ribu|rb|juta|jt))?|\d+(?:[.,]\d+)?\s?(?:ribu|juta)\s?rupiah)\b",
    flags=re.IGNORECASE,
)
_SCHEDULE_PATTERN = re.compile(
    r"\b(?:hari\s+ini|besok|lusa|senin|selasa|rabu|kamis|jumat|sabtu|minggu|"
    r"jam\s+\d{1,2}(?:[:.]\d{2})?(?:\s?(?:pagi|siang|sore|malam|wib|wita|wit))?|"
    r"pukul\s+\d{1,2}(?:[:.]\d{2})?(?:\s?(?:wib|wita|wit))?)\b",
    flags=re.IGNORECASE,
)
_LINK_OR_APK_PATTERN = re.compile(
    r"(?:https?://\S+|\b[\w.-]+\.(?:apk|xyz|top|click|link)\b)",
    flags=re.IGNORECASE,
)
_ORG_PATTERN = re.compile(
    r"\b(?:bank\s+[a-z0-9]+|bca|bri|bni|mandiri|bsi|jne|j&t|sicepat|anteraja|pos\s+indonesia|bpjs|polri|pln|telkom|indihome)\b",
    flags=re.IGNORECASE,
)

_INTENT_TEMPLATES: dict[str, str] = {
    "penipuan_otp_apk": "Indikasi penipuan rekayasa sosial (permintaan OTP/PIN atau file APK berbahaya)",
    "telemarketing": "Penawaran produk/promosi komersial (telemarketing)",
    "pelanggan_komplain": "Penyampaian keluhan pelanggan dan permintaan penyelesaian/refund",
    "pesanan_layanan": "Permintaan pemesanan produk, booking jadwal, atau informasi layanan",
    "darurat": "Pelaporan situasi darurat yang membutuhkan eskalasi manusia segera",
}

_ACTION_LABELS: dict[str, str] = {
    ACTION_BLOCK: "BLOKIR OTOMATIS",
    "screening_ai": "SCREENING AI",
    ACTION_ESCALATE_HUMAN: "TERUSKAN KE MANUSIA",
}


@dataclass(frozen=True)
class CallSummary:
    """Structured call summary and WhatsApp-ready digest."""

    caller_intent: str
    brief_summary: str
    entities: dict[str, list[str]]
    follow_up_actions: list[str]
    whatsapp_summary: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CallAnalysis:
    """Combined output of call screening and call summarization."""

    screening: ScreeningResult
    summary: CallSummary

    def to_dict(self) -> dict[str, Any]:
        return {
            "screening": self.screening.to_dict(),
            "summary": self.summary.to_dict(),
        }


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = re.sub(r"\s+", " ", item.strip())
        key = cleaned.lower()
        if cleaned and key not in seen:
            seen.add(key)
            result.append(cleaned)
    return result


def extract_entities(transcript: str, caller_number: str = "") -> dict[str, list[str]]:
    """Extract key operational and security entities from an Indonesian transcript."""
    phones = _PHONE_PATTERN.findall(transcript)
    if caller_number and _PHONE_PATTERN.fullmatch(caller_number.strip()):
        phones = [caller_number.strip(), *phones]

    order_ids = _TICKET_OR_ORDER_PATTERN.findall(transcript)
    amounts = _RUPIAH_PATTERN.findall(transcript)
    schedules = _SCHEDULE_PATTERN.findall(transcript)
    suspicious_artifacts = _LINK_OR_APK_PATTERN.findall(transcript)
    organizations = _ORG_PATTERN.findall(transcript)

    return {
        "phone_numbers": _dedupe_preserve_order(phones),
        "order_or_ticket_ids": _dedupe_preserve_order([oid.upper() for oid in order_ids]),
        "amounts": _dedupe_preserve_order(amounts),
        "schedules": _dedupe_preserve_order(schedules),
        "suspicious_links_or_apk": _dedupe_preserve_order(suspicious_artifacts),
        "organizations_mentioned": _dedupe_preserve_order([org.upper() if len(org) <= 4 else org.title() for org in organizations]),
    }


def _build_follow_up_actions(
    screening: ScreeningResult,
    entities: dict[str, list[str]],
) -> list[str]:
    actions: list[str] = []

    if screening.category == "penipuan_otp_apk":
        actions.append(f"Tambahkan nomor {screening.caller_number} ke daftar blokir internal.")
        actions.append("Jangan pernah membagikan kode OTP, PIN, atau menginstal file .apk dari penelepon.")
        if entities["suspicious_links_or_apk"]:
            actions.append(
                f"Laporkan artefak mencurigakan ({', '.join(entities['suspicious_links_or_apk'])}) ke tim keamanan."
            )
    elif screening.category == "darurat":
        actions.append("Hubungi balik penelepon segera melalui hotline prioritas manusia.")
        actions.append("Verifikasi lokasi dan status keselamatan/akun dalam < 2 menit.")
        if entities["organizations_mentioned"]:
            actions.append(
                f"Koordinasikan eskalasi dengan pihak terkait ({', '.join(entities['organizations_mentioned'])})."
            )
    elif screening.category == "pelanggan_komplain":
        if entities["order_or_ticket_ids"]:
            actions.append(
                f"Buka tiket prioritas CS untuk referensi {', '.join(entities['order_or_ticket_ids'])}."
            )
        else:
            actions.append("Minta nomor pesanan/invoice dan bukti foto dari pelanggan via WhatsApp.")
        if entities["amounts"]:
            actions.append(f"Verifikasi nilai klaim/refund sebesar {', '.join(entities['amounts'])}.")
        actions.append("Berikan pembaruan status penyelesaian maksimal dalam 1x24 jam.")
    elif screening.category == "telemarketing":
        actions.append("Simpan log panggilan di arsip promosi (tidak perlu menghubungi balik).")
        actions.append("Aktifkan penyaringan AI otomatis jika nomor kembali menelepon.")
    else:  # pesanan_layanan
        actions.append("Konfirmasi ketersediaan layanan/stok dan rincian harga kepada calon pelanggan.")
        if entities["schedules"]:
            actions.append(f"Kunci slot jadwal yang diminta ({', '.join(entities['schedules'])}).")
        actions.append("Kirim tautan konfirmasi pemesanan atau invoice awal via WhatsApp.")

    return actions


def _build_brief_summary(transcript: str, screening: ScreeningResult, entities: dict[str, list[str]]) -> str:
    cleaned = re.sub(r"\s+", " ", transcript.strip())
    snippet = cleaned if len(cleaned) <= 160 else f"{cleaned[:157].rstrip()}..."
    highlights: list[str] = []
    if entities["order_or_ticket_ids"]:
        highlights.append(f"Ref: {', '.join(entities['order_or_ticket_ids'])}")
    if entities["amounts"]:
        highlights.append(f"Nominal: {', '.join(entities['amounts'])}")
    if entities["schedules"]:
        highlights.append(f"Jadwal: {', '.join(entities['schedules'])}")
    if entities["suspicious_links_or_apk"]:
        highlights.append(f"Artefak: {', '.join(entities['suspicious_links_or_apk'])}")

    suffix = f" ({' | '.join(highlights)})" if highlights else ""
    return f"[{screening.category_label}] {snippet}{suffix}"


def format_whatsapp_summary(
    screening: ScreeningResult,
    caller_intent: str,
    entities: dict[str, list[str]],
    follow_up_actions: list[str],
) -> str:
    """Format a concise, ready-to-send WhatsApp digest in Bahasa Indonesia."""
    action_label = _ACTION_LABELS.get(screening.recommended_action, screening.recommended_action.upper())

    entity_lines: list[str] = []
    label_map = [
        ("order_or_ticket_ids", "ID Order/Tiket"),
        ("amounts", "Nominal"),
        ("schedules", "Jadwal"),
        ("organizations_mentioned", "Instansi/Merek"),
        ("suspicious_links_or_apk", "Tautan/APK"),
    ]
    for key, label in label_map:
        values = entities.get(key, [])
        if values:
            entity_lines.append(f"- {label}: {', '.join(values)}")

    entity_block = "\n".join(entity_lines) if entity_lines else "- Tidak ada entitas khusus terdeteksi"
    actions_block = "\n".join(f"{idx}. {item}" for idx, item in enumerate(follow_up_actions, start=1))

    return (
        "*RINGKASAN PANGGILAN AI GATEWAY*\n"
        f"• Penelepon: {screening.caller_number}\n"
        f"• Kategori: {screening.category_label} (`{screening.category}`)\n"
        f"• Skor Risiko: {screening.risk_score}/100\n"
        f"• Aksi: *{action_label}* (Antrean: `{screening.routing_queue}`)\n"
        f"• Niat Penelepon: {caller_intent}\n\n"
        "*Entitas Utama:*\n"
        f"{entity_block}\n\n"
        "*Tindak Lanjut:*\n"
        f"{actions_block}"
    )


def summarize_call(
    transcript: str,
    screening: ScreeningResult | None = None,
    caller_number: str = "Tidak diketahui",
) -> CallSummary:
    """Extract intent, entities, follow-up actions, and a WhatsApp-ready summary."""
    result = screening or screen_call(transcript=transcript, caller_number=caller_number)
    entities = extract_entities(transcript=transcript, caller_number=result.caller_number)
    caller_intent = _INTENT_TEMPLATES.get(result.category, "Panggilan masuk umum")
    follow_up_actions = _build_follow_up_actions(screening=result, entities=entities)
    brief_summary = _build_brief_summary(transcript=transcript, screening=result, entities=entities)
    whatsapp_summary = format_whatsapp_summary(
        screening=result,
        caller_intent=caller_intent,
        entities=entities,
        follow_up_actions=follow_up_actions,
    )

    return CallSummary(
        caller_intent=caller_intent,
        brief_summary=brief_summary,
        entities=entities,
        follow_up_actions=follow_up_actions,
        whatsapp_summary=whatsapp_summary,
    )


def analyze_call(
    transcript: str,
    caller_number: str = "Tidak diketahui",
) -> CallAnalysis:
    """Run full call screening + summarization pipeline on a Bahasa Indonesia transcript."""
    screening = screen_call(transcript=transcript, caller_number=caller_number)
    summary = summarize_call(transcript=transcript, screening=screening, caller_number=caller_number)
    return CallAnalysis(screening=screening, summary=summary)
