"""Bahasa Indonesia call transcript classifier, risk scorer, and intent router."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

ACTION_BLOCK = "blokir"
ACTION_SCREEN_AI = "screening_ai"
ACTION_ESCALATE_HUMAN = "teruskan_manusia"

CALL_CATEGORIES: tuple[str, ...] = (
    "penipuan_otp_apk",
    "telemarketing",
    "pelanggan_komplain",
    "pesanan_layanan",
    "darurat",
)

CATEGORY_LABELS: dict[str, str] = {
    "penipuan_otp_apk": "Penipuan OTP / File APK",
    "telemarketing": "Telemarketing / Penawaran",
    "pelanggan_komplain": "Komplain Pelanggan",
    "pesanan_layanan": "Pesanan & Booking Layanan",
    "darurat": "Panggilan Darurat",
}

ROUTING_QUEUES: dict[str, str] = {
    "penipuan_otp_apk": "security_blacklist",
    "telemarketing": "ai_voicemail_promo",
    "pelanggan_komplain": "cs_priority_queue",
    "pesanan_layanan": "sales_booking_desk",
    "darurat": "emergency_hotline",
}

AI_VOICE_PROMPTS: dict[str, str] = {
    "penipuan_otp_apk": (
        "Sistem mendeteksi permintaan kredensial sensitif atau tautan tidak resmi. "
        "Panggilan ini dihentikan otomatis demi keamanan pemilik nomor."
    ),
    "telemarketing": (
        "Halo, Anda terhubung dengan asisten AI. Pemilik nomor sedang tidak menerima "
        "penawaran promosi. Silakan sebutkan nama perusahaan dan ringkasan penawaran Anda."
    ),
    "pelanggan_komplain": (
        "Mohon maaf atas ketidaknyamanan Anda. Asisten AI telah mencatat nomor pesanan "
        "dan keluhan Anda, lalu segera meneruskan panggilan ke agen layanan pelanggan."
    ),
    "pesanan_layanan": (
        "Halo, terima kasih telah menghubungi kami. Asisten AI siap mencatat detail pesanan, "
        "jadwal, dan lokasi Anda sebelum diteruskan ke tim operasional."
    ),
    "darurat": (
        "Panggilan darurat terdeteksi. Sistem segera menyambungkan Anda langsung ke "
        "operator manusia prioritas tertinggi sekarang juga."
    ),
}

# Pattern tuple: (regex, weight, human-readable Indonesian indicator)
_CATEGORY_RULES: dict[str, list[tuple[str, int, str]]] = {
    "penipuan_otp_apk": [
        (r"\botp\b", 40, "Meminta kode OTP"),
        (r"\.apk\b|\bfile\s+apk\b|\baplikasi\s+apk\b", 45, "Menyebut file instalasi .apk"),
        (r"\bkode\s+(verifikasi|rahasia|6\s*digit|enam\s*digit|aktivasi)\b", 35, "Meminta kode verifikasi rahasia"),
        (r"\b(pin\s+(atm|m-?banking|kartu)|cvv|password|kata\s+sandi)\b", 40, "Meminta PIN/CVV/kata sandi"),
        (r"\b(instal|install|unduh|download)\s+(aplikasi|file|resi|undangan|surat\s+tilang)\b", 35, "Mengarahkan instalasi file mencurigakan"),
        (r"\b(undangan\s+pernikahan|surat\s+tilang|foto\s+paket|cek\s+resi)\b.*\b(apk|klik|link|tautan)\b", 35, "Modus phising undangan/resi/tilang"),
        (r"\b(tarif\s+transfer\s+naik|biaya\s+admin\s+150|rekening\s+(anda\s+)?akan\s+diblokir)\b", 35, "Ancaman perubahan tarif/blokir rekening palsu"),
        (r"\b(menang\s+undian|hadiah\s+uang\s+tunai|transfer\s+pajak\s+hadiah)\b", 30, "Modus hadiah undian palsu"),
        (r"\b(klik\s+link|klik\s+tautan|isi\s+formulir\s+di\s+link)\b", 22, "Mengarahkan klik tautan eksternal"),
        (r"\b(jangan\s+bilang\s+siapa|segera\s+kirim\s+kode|sekarang\s+juga\s+verifikasi)\b", 20, "Tekanan urgensi khas rekayasa sosial"),
    ],
    "darurat": [
        (r"\b(darurat|emergency|gawat\s+darurat|urgent\s+banget)\b", 40, "Menyebut kondisi darurat"),
        (r"\b(kecelakaan|tabrakan|terluka|berdarah|pingsan|serangan\s+jantung)\b", 45, "Insiden medis atau kecelakaan"),
        (r"\b(kebakaran|api\s+membesar|kebocoran\s+gas|banjir\s+masuk)\b", 45, "Bahaya kebakaran/gas/bencana"),
        (r"\b(ambulans|igd|rumah\s+sakit|pemadam\s+kebakaran|polisi)\b", 35, "Membutuhkan layanan tanggap darurat"),
        (r"\b(perampokan|pencurian|kebobolan|ancaman\s+fisik|orang\s+asing\s+masuk)\b", 40, "Insiden keamanan fisik"),
        (r"\b(saldo\s+(saya\s+)?(terkuras|hilang|dibobol)|rekening\s+(saya\s+)?dibobol|kartu\s+(saya\s+)?hilang)\b", 38, "Darurat finansial/kartu hilang"),
        (r"\b(tolong\s+cepat|segera\s+kirim\s+bantuan|butuh\s+bantuan\s+sekarang)\b", 28, "Permintaan bantuan segera"),
    ],
    "telemarketing": [
        (r"\b(penawaran\s+(khusus|spesial|eksklusif|terbatas))\b", 32, "Penawaran promosi khusus"),
        (r"\b(kartu\s+kredit|kta|kredit\s+tanpa\s+agunan|pinjaman\s+dana|dana\s+tunai)\b", 35, "Penawaran produk kredit/pinjaman"),
        (r"\b(asuransi\s+(jiwa|kesehatan|kendaraan|pendidikan)|premi\s+bulanan)\b", 32, "Penawaran polis asuransi"),
        (r"\b(cicilan\s+0\s*%|cicilan\s+nol\s+persen|bunga\s+rendah|bebas\s+iuran\s+tahunan)\b", 28, "Iming-iming cicilan/bunga promo"),
        (r"\b(limit\s+hingga|cashback|voucher\s+belanja|promo\s+bulan\s+ini|diskon\s+hingga)\b", 24, "Promosi limit/cashback/diskon"),
        (r"\b(hanya\s+butuh\s+\d+\s+menit|apakah\s+bapak/ibu\s+berminat|boleh\s+minta\s+waktunya)\b", 20, "Pola pembuka skrip telemarketing"),
        (r"\b(upgrade\s+kartu|program\s+loyalitas|investasi\s+profit|trading\s+forex)\b", 26, "Penawaran upgrade/investasi"),
    ],
    "pelanggan_komplain": [
        (r"\b(komplain|keluhan|kecewa\s+berat|sangat\s+kecewa)\b", 35, "Penelepon menyampaikan keluhan"),
        (r"\b(barang\s+rusak|pecah|retak|cacat|bocor|tidak\s+berfungsi|mati\s+total)\b", 32, "Laporan produk rusak/cacat"),
        (r"\b(minta\s+refund|pengembalian\s+dana|retur\s+barang|ganti\s+rugi|kompensasi)\b", 35, "Permintaan refund/retur"),
        (r"\b(belum\s+sampai|terlambat|telat\s+kirim|salah\s+kirim|barang\s+kurang)\b", 28, "Masalah pengiriman/pesanan tidak sesuai"),
        (r"\b(gangguan|error|tidak\s+bisa\s+login|koneksi\s+mati|internet\s+mati|aplikasi\s+bermasalah)\b", 26, "Kendala teknis layanan"),
        (r"\b(tagihan\s+salah|dobel\s+tagihan|kelebihan\s+bayar|dipotong\s+dua\s+kali)\b", 32, "Masalah penagihan/pembayaran"),
        (r"\b(sudah\s+lapor|belum\s+ada\s+tindak\s+lanjut|tidak\s+ada\s+respon)\b", 22, "Eskalasi keluhan berulang"),
    ],
    "pesanan_layanan": [
        (r"\b(mau\s+pesan|ingin\s+pesan|pesan\s+layanan|mau\s+order|ingin\s+order|mau\s+beli)\b", 35, "Permintaan pemesanan baru"),
        (r"\b(booking|reservasi|jadwalkan|jadwal\s+servis|jadwal\s+teknisi)\b", 34, "Permintaan booking/jadwal layanan"),
        (r"\b(servis\s+ac|cuci\s+ac|katering|pasang\s+baru|berlangganan|daftar\s+layanan)\b", 28, "Menyebut jenis layanan spesifik"),
        (r"\b(cek\s+stok|apakah\s+tersedia|harga\s+berapa|minta\s+penawaran|quotation)\b", 25, "Pertanyaan ketersediaan/harga"),
        (r"\b(kirim\s+ke\s+alamat|antar\s+ke|untuk\s+besok|hari\s+sabtu|hari\s+minggu|jam\s+\d{1,2})\b", 18, "Detail jadwal atau lokasi pengiriman"),
        (r"\b(konfirmasi\s+pesanan|ubah\s+jadwal|reschedule)\b", 24, "Konfirmasi atau ubah jadwal pesanan"),
    ],
}

_HUMAN_HANDOFF_PATTERNS: list[str] = [
    r"\b(bicara\s+dengan\s+(orang|manusia|admin|cs|staf))\b",
    r"\b(sambungkan\s+ke\s+(cs|admin|operator|manusia))\b",
    r"\b(butuh\s+penawaran\s+korporat|kontrak\s+tahunan)\b",
]


@dataclass(frozen=True)
class ScreeningResult:
    """Structured output of Bahasa Indonesia call screening."""

    category: str
    category_label: str
    risk_score: int
    recommended_action: str
    routing_queue: str
    confidence: float
    matched_indicators: list[str]
    category_scores: dict[str, int]
    ai_voice_response: str
    caller_number: str = "Tidak diketahui"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_transcript(transcript: str) -> str:
    """Normalize Indonesian call transcript for deterministic pattern matching."""
    cleaned = transcript.strip().lower()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def _compute_category_scores(normalized_text: str) -> tuple[dict[str, int], dict[str, list[str]]]:
    scores: dict[str, int] = {cat: 0 for cat in CALL_CATEGORIES}
    indicators: dict[str, list[str]] = {cat: [] for cat in CALL_CATEGORIES}

    for category, rules in _CATEGORY_RULES.items():
        for pattern, weight, label in rules:
            if re.search(pattern, normalized_text, flags=re.IGNORECASE):
                scores[category] += weight
                if label not in indicators[category]:
                    indicators[category].append(label)

    return scores, indicators


def _determine_risk_and_action(
    category: str,
    raw_score: int,
    normalized_text: str,
    caller_number: str,
) -> tuple[int, str]:
    """Map category and signal strength to risk_score (0-100) and recommended action."""
    unknown_caller_bonus = 5 if caller_number.strip().lower() in ("", "unknown", "private", "tidak diketahui") else 0

    if category == "penipuan_otp_apk":
        risk = min(100, max(72, 48 + raw_score + unknown_caller_bonus))
        action = ACTION_BLOCK if risk >= 65 else ACTION_SCREEN_AI
        return risk, action

    if category == "darurat":
        risk = min(98, max(75, 55 + int(raw_score * 0.6)))
        return risk, ACTION_ESCALATE_HUMAN

    if category == "telemarketing":
        risk = min(75, max(42, 30 + int(raw_score * 0.55) + unknown_caller_bonus))
        return risk, ACTION_SCREEN_AI

    if category == "pelanggan_komplain":
        risk = min(65, max(28, 22 + int(raw_score * 0.45)))
        return risk, ACTION_ESCALATE_HUMAN

    # pesanan_layanan (default benign category)
    risk = min(35, max(8, 12 + int(raw_score * 0.2)))
    wants_human = any(re.search(pat, normalized_text, flags=re.IGNORECASE) for pat in _HUMAN_HANDOFF_PATTERNS)
    action = ACTION_ESCALATE_HUMAN if wants_human else ACTION_SCREEN_AI
    return risk, action


def screen_call(
    transcript: str,
    caller_number: str = "Tidak diketahui",
) -> ScreeningResult:
    """Classify a Bahasa Indonesia call transcript and determine routing action.

    Args:
        transcript: Speech-to-text call transcript in Bahasa Indonesia.
        caller_number: Optional caller phone number or identifier.

    Returns:
        ScreeningResult with category, risk_score, recommended_action, and routing metadata.
    """
    normalized = normalize_transcript(transcript)
    scores, indicators = _compute_category_scores(normalized)

    # Priority tie-breaking favors security & safety first
    priority_order = [
        "penipuan_otp_apk",
        "darurat",
        "pelanggan_komplain",
        "telemarketing",
        "pesanan_layanan",
    ]

    best_category = "pesanan_layanan"
    best_score = 0
    for cat in priority_order:
        if scores[cat] > best_score:
            best_score = scores[cat]
            best_category = cat

    total_score = sum(scores.values())
    if best_score == 0:
        confidence = 0.35
        matched = ["Tidak ada pola khusus; diarahkan ke penyaringan AI standar"]
    else:
        ratio = best_score / max(total_score, 1)
        strength = min(1.0, best_score / 70.0)
        confidence = round(min(0.99, max(0.50, 0.45 * ratio + 0.55 * strength)), 2)
        matched = indicators[best_category]

    risk_score, recommended_action = _determine_risk_and_action(
        category=best_category,
        raw_score=best_score,
        normalized_text=normalized,
        caller_number=caller_number,
    )

    return ScreeningResult(
        category=best_category,
        category_label=CATEGORY_LABELS[best_category],
        risk_score=risk_score,
        recommended_action=recommended_action,
        routing_queue=ROUTING_QUEUES[best_category],
        confidence=confidence,
        matched_indicators=matched,
        category_scores=scores,
        ai_voice_response=AI_VOICE_PROMPTS[best_category],
        caller_number=caller_number or "Tidak diketahui",
    )
