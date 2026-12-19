export type CallCategory =
  | "penipuan_otp_apk"
  | "telemarketing"
  | "pelanggan_komplain"
  | "pesanan_layanan"
  | "darurat";

export type RecommendedAction = "blokir" | "screening_ai" | "teruskan_manusia";

export interface ScreeningResult {
  category: CallCategory;
  category_label: string;
  risk_score: number;
  recommended_action: RecommendedAction;
  routing_queue: string;
  confidence: number;
  matched_indicators: string[];
  category_scores: Record<CallCategory, number>;
  ai_voice_response: string;
  caller_number: string;
}

export interface CallSummary {
  caller_intent: string;
  brief_summary: string;
  entities: {
    phone_numbers: string[];
    order_or_ticket_ids: string[];
    amounts: string[];
    schedules: string[];
    suspicious_links_or_apk: string[];
    organizations_mentioned: string[];
  };
  follow_up_actions: string[];
  whatsapp_summary: string;
}

export interface CallAnalysis {
  screening: ScreeningResult;
  summary: CallSummary;
}

export interface SampleCall {
  id: string;
  label: string;
  caller_number: string;
  transcript: string;
}

export const SAMPLE_CALLS: SampleCall[] = [
  {
    id: "call-001",
    label: "Penipuan OTP / APK Kurir",
    caller_number: "+6281299988877",
    transcript:
      "Halo Pak, saya dari kurir JNE. Paket Anda tertahan di gudang. Tolong instal file resi_paket.apk yang saya kirim di WhatsApp lalu sebutkan kode OTP 6 digit untuk verifikasi sekarang juga.",
  },
  {
    id: "call-002",
    label: "Telemarketing Kartu Kredit",
    caller_number: "+622150998811",
    transcript:
      "Selamat siang Bapak/Ibu, ini penawaran khusus kartu kredit bebas iuran tahunan dengan limit hingga Rp 50 juta dan cicilan 0% untuk promo bulan ini. Hanya butuh 2 menit, apakah Bapak/Ibu berminat?",
  },
  {
    id: "call-003",
    label: "Komplain Pelanggan & Refund",
    caller_number: "+6281122334455",
    transcript:
      "Siang Mbak, saya mau komplain untuk pesanan #INV-2026-4412. Barang baru sampai hari ini tapi layarnya retak dan tidak berfungsi. Saya minta refund Rp 1.250.000 secepatnya ya.",
  },
  {
    id: "call-004",
    label: "Pesanan & Booking Servis",
    caller_number: "+6281377889900",
    transcript:
      "Halo Kak, saya mau pesan layanan cuci AC untuk 3 unit di rumah daerah Kemang. Bisa booking jadwal teknisi untuk besok jam 10 pagi? Harga berapa ya totalnya?",
  },
  {
    id: "call-005",
    label: "Darurat Rekening Dibobol",
    caller_number: "+6281700011223",
    transcript:
      "Halo tolong cepat, kondisi darurat! Kartu ATM BCA saya baru hilang dan saldo saya terkuras Rp 8.500.000 barusan. Tolong segera blokir rekening dan kirim bantuan sekarang!",
  },
];

const CATEGORY_LABELS: Record<CallCategory, string> = {
  penipuan_otp_apk: "Penipuan OTP / File APK",
  telemarketing: "Telemarketing / Penawaran",
  pelanggan_komplain: "Komplain Pelanggan",
  pesanan_layanan: "Pesanan & Booking Layanan",
  darurat: "Panggilan Darurat",
};

const ROUTING_QUEUES: Record<CallCategory, string> = {
  penipuan_otp_apk: "security_blacklist",
  telemarketing: "ai_voicemail_promo",
  pelanggan_komplain: "cs_priority_queue",
  pesanan_layanan: "sales_booking_desk",
  darurat: "emergency_hotline",
};

const AI_VOICE_PROMPTS: Record<CallCategory, string> = {
  penipuan_otp_apk:
    "Sistem mendeteksi permintaan kredensial sensitif atau tautan tidak resmi. Panggilan ini dihentikan otomatis demi keamanan pemilik nomor.",
  telemarketing:
    "Halo, Anda terhubung dengan asisten AI. Pemilik nomor sedang tidak menerima penawaran promosi. Silakan sebutkan nama perusahaan dan ringkasan penawaran Anda.",
  pelanggan_komplain:
    "Mohon maaf atas ketidaknyamanan Anda. Asisten AI telah mencatat nomor pesanan dan keluhan Anda, lalu segera meneruskan panggilan ke agen layanan pelanggan.",
  pesanan_layanan:
    "Halo, terima kasih telah menghubungi kami. Asisten AI siap mencatat detail pesanan, jadwal, dan lokasi Anda sebelum diteruskan ke tim operasional.",
  darurat:
    "Panggilan darurat terdeteksi. Sistem segera menyambungkan Anda langsung ke operator manusia prioritas tertinggi sekarang juga.",
};

const INTENT_TEMPLATES: Record<CallCategory, string> = {
  penipuan_otp_apk:
    "Indikasi penipuan rekayasa sosial (permintaan OTP/PIN atau file APK berbahaya)",
  telemarketing: "Penawaran produk/promosi komersial (telemarketing)",
  pelanggan_komplain: "Penyampaian keluhan pelanggan dan permintaan penyelesaian/refund",
  pesanan_layanan: "Permintaan pemesanan produk, booking jadwal, atau informasi layanan",
  darurat: "Pelaporan situasi darurat yang membutuhkan eskalasi manusia segera",
};

const RULES: Record<CallCategory, Array<[RegExp, number, string]>> = {
  penipuan_otp_apk: [
    [/\botp\b/i, 40, "Meminta kode OTP"],
    [/\.apk\b|\bfile\s+apk\b|\baplikasi\s+apk\b/i, 45, "Menyebut file instalasi .apk"],
    [/\bkode\s+(verifikasi|rahasia|6\s*digit|enam\s*digit|aktivasi)\b/i, 35, "Meminta kode verifikasi rahasia"],
    [/\b(pin\s+(atm|m-?banking|kartu)|cvv|password|kata\s+sandi)\b/i, 40, "Meminta PIN/CVV/kata sandi"],
    [/\b(instal|install|unduh|download)\s+(aplikasi|file|resi|undangan|surat\s+tilang)\b/i, 35, "Mengarahkan instalasi file mencurigakan"],
    [/\b(tarif\s+transfer\s+naik|biaya\s+admin\s+150|rekening\s+(anda\s+)?akan\s+diblokir)\b/i, 35, "Ancaman perubahan tarif/blokir rekening palsu"],
    [/\b(klik\s+link|klik\s+tautan)\b/i, 22, "Mengarahkan klik tautan eksternal"],
  ],
  darurat: [
    [/\b(darurat|emergency|gawat\s+darurat|urgent\s+banget)\b/i, 40, "Menyebut kondisi darurat"],
    [/\b(kecelakaan|tabrakan|terluka|berdarah|pingsan|serangan\s+jantung)\b/i, 45, "Insiden medis atau kecelakaan"],
    [/\b(kebakaran|api\s+membesar|kebocoran\s+gas|banjir\s+masuk)\b/i, 45, "Bahaya kebakaran/gas/bencana"],
    [/\b(ambulans|igd|rumah\s+sakit|pemadam\s+kebakaran|polisi)\b/i, 35, "Membutuhkan layanan tanggap darurat"],
    [/\b(saldo\s+(saya\s+)?(terkuras|hilang|dibobol)|rekening\s+(saya\s+)?dibobol|kartu\s+(saya\s+)?hilang)\b/i, 38, "Darurat finansial/kartu hilang"],
    [/\b(tolong\s+cepat|segera\s+kirim\s+bantuan|butuh\s+bantuan\s+sekarang)\b/i, 28, "Permintaan bantuan segera"],
  ],
  telemarketing: [
    [/\b(penawaran\s+(khusus|spesial|eksklusif|terbatas))\b/i, 32, "Penawaran promosi khusus"],
    [/\b(kartu\s+kredit|kta|kredit\s+tanpa\s+agunan|pinjaman\s+dana|dana\s+tunai)\b/i, 35, "Penawaran produk kredit/pinjaman"],
    [/\b(asuransi\s+(jiwa|kesehatan|kendaraan|pendidikan)|premi\s+bulanan)\b/i, 32, "Penawaran polis asuransi"],
    [/\b(cicilan\s+0\s*%|bunga\s+rendah|bebas\s+iuran\s+tahunan)\b/i, 28, "Iming-iming cicilan/bunga promo"],
    [/\b(limit\s+hingga|cashback|promo\s+bulan\s+ini|diskon\s+hingga)\b/i, 24, "Promosi limit/cashback/diskon"],
    [/\b(hanya\s+butuh\s+\d+\s+menit|apakah\s+bapak\/ibu\s+berminat)\b/i, 20, "Pola pembuka skrip telemarketing"],
  ],
  pelanggan_komplain: [
    [/\b(komplain|keluhan|kecewa\s+berat|sangat\s+kecewa)\b/i, 35, "Penelepon menyampaikan keluhan"],
    [/\b(barang\s+rusak|pecah|retak|cacat|bocor|tidak\s+berfungsi|mati\s+total)\b/i, 32, "Laporan produk rusak/cacat"],
    [/\b(minta\s+refund|pengembalian\s+dana|retur\s+barang|ganti\s+rugi)\b/i, 35, "Permintaan refund/retur"],
    [/\b(belum\s+sampai|terlambat|telat\s+kirim|salah\s+kirim|barang\s+kurang)\b/i, 28, "Masalah pengiriman/pesanan tidak sesuai"],
    [/\b(gangguan|error|tidak\s+bisa\s+login|tagihan\s+salah)\b/i, 26, "Kendala teknis/penagihan"],
  ],
  pesanan_layanan: [
    [/\b(mau\s+pesan|ingin\s+pesan|pesan\s+layanan|mau\s+order|mau\s+beli)\b/i, 35, "Permintaan pemesanan baru"],
    [/\b(booking|reservasi|jadwalkan|jadwal\s+servis|jadwal\s+teknisi)\b/i, 34, "Permintaan booking/jadwal layanan"],
    [/\b(servis\s+ac|cuci\s+ac|katering|pasang\s+baru|berlangganan)\b/i, 28, "Menyebut jenis layanan spesifik"],
    [/\b(cek\s+stok|apakah\s+tersedia|harga\s+berapa|minta\s+penawaran)\b/i, 25, "Pertanyaan ketersediaan/harga"],
    [/\b(kirim\s+ke\s+alamat|untuk\s+besok|jam\s+\d{1,2})\b/i, 18, "Detail jadwal atau lokasi pengiriman"],
  ],
};

function dedupe(values: string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const v of values) {
    const clean = v.trim().replace(/\s+/g, " ");
    const key = clean.toLowerCase();
    if (clean && !seen.has(key)) {
      seen.add(key);
      out.push(clean);
    }
  }
  return out;
}

export function analyzeCallLocally(
  transcript: string,
  callerNumber = "Tidak diketahui"
): CallAnalysis {
  const normalized = transcript.trim().toLowerCase().replace(/\s+/g, " ");
  const scores: Record<CallCategory, number> = {
    penipuan_otp_apk: 0,
    telemarketing: 0,
    pelanggan_komplain: 0,
    pesanan_layanan: 0,
    darurat: 0,
  };
  const indicators: Record<CallCategory, string[]> = {
    penipuan_otp_apk: [],
    telemarketing: [],
    pelanggan_komplain: [],
    pesanan_layanan: [],
    darurat: [],
  };

  (Object.keys(RULES) as CallCategory[]).forEach((cat) => {
    for (const [pattern, weight, label] of RULES[cat]) {
      if (pattern.test(normalized)) {
        scores[cat] += weight;
        if (!indicators[cat].includes(label)) {
          indicators[cat].push(label);
        }
      }
    }
  });

  const priority: CallCategory[] = [
    "penipuan_otp_apk",
    "darurat",
    "pelanggan_komplain",
    "telemarketing",
    "pesanan_layanan",
  ];
  let bestCat: CallCategory = "pesanan_layanan";
  let bestScore = 0;
  for (const cat of priority) {
    if (scores[cat] > bestScore) {
      bestScore = scores[cat];
      bestCat = cat;
    }
  }

  const total = Object.values(scores).reduce((acc, v) => acc + v, 0);
  const confidence =
    bestScore === 0
      ? 0.35
      : Number(
          Math.min(
            0.99,
            Math.max(0.5, 0.45 * (bestScore / Math.max(total, 1)) + 0.55 * Math.min(1, bestScore / 70))
          ).toFixed(2)
        );

  let riskScore = 16;
  let action: RecommendedAction = "screening_ai";
  if (bestCat === "penipuan_otp_apk") {
    riskScore = Math.min(100, Math.max(72, 48 + bestScore));
    action = riskScore >= 65 ? "blokir" : "screening_ai";
  } else if (bestCat === "darurat") {
    riskScore = Math.min(98, Math.max(75, 55 + Math.floor(bestScore * 0.6)));
    action = "teruskan_manusia";
  } else if (bestCat === "telemarketing") {
    riskScore = Math.min(75, Math.max(42, 30 + Math.floor(bestScore * 0.55)));
    action = "screening_ai";
  } else if (bestCat === "pelanggan_komplain") {
    riskScore = Math.min(65, Math.max(28, 22 + Math.floor(bestScore * 0.45)));
    action = "teruskan_manusia";
  } else {
    riskScore = Math.min(35, Math.max(8, 12 + Math.floor(bestScore * 0.2)));
    action = /\b(bicara\s+dengan\s+(orang|manusia|admin|cs)|sambungkan\s+ke\s+cs)\b/i.test(normalized)
      ? "teruskan_manusia"
      : "screening_ai";
  }

  const entities = {
    phone_numbers: dedupe([
      ...(callerNumber.match(/(?:\+62|62|0)8[1-9][0-9\- ]{7,12}/g) ?? []),
      ...(transcript.match(/(?:\+62|62|0)8[1-9][0-9\- ]{7,12}/g) ?? []),
    ]),
    order_or_ticket_ids: dedupe(
      (transcript.match(/(?:#?[A-Z]{2,5}[-/]\d{2,4}[-/]?\d{2,6}|\b(?:INV|ORD|TKT|RESI)[-_#]?\d{3,10}\b)/gi) ?? []).map(
        (v) => v.toUpperCase()
      )
    ),
    amounts: dedupe(
      transcript.match(/\b(?:rp\.?\s?\d[\d.,]*(?:\s?(?:ribu|rb|juta|jt))?)\b/gi) ?? []
    ),
    schedules: dedupe(
      transcript.match(
        /\b(?:hari\s+ini|besok|lusa|senin|selasa|rabu|kamis|jumat|sabtu|minggu|jam\s+\d{1,2}(?:[:.]\d{2})?(?:\s?(?:pagi|siang|sore|malam|wib|wita|wit))?)\b/gi
      ) ?? []
    ),
    suspicious_links_or_apk: dedupe(
      transcript.match(/(?:https?:\/\/\S+|\b[\w.-]+\.(?:apk|xyz|top|click|link)\b)/gi) ?? []
    ),
    organizations_mentioned: dedupe(
      transcript.match(/\b(?:bank\s+[a-z0-9]+|bca|bri|bni|mandiri|bsi|jne|j&t|sicepat|bpjs|pln|indihome)\b/gi) ?? []
    ),
  };

  const followUps: string[] = [];
  if (bestCat === "penipuan_otp_apk") {
    followUps.push(`Tambahkan nomor ${callerNumber} ke daftar blokir internal.`);
    followUps.push("Jangan membagikan kode OTP, PIN, atau menginstal file .apk dari penelepon.");
  } else if (bestCat === "darurat") {
    followUps.push("Hubungi balik penelepon segera melalui hotline prioritas manusia.");
    followUps.push("Verifikasi lokasi dan status keselamatan/akun dalam < 2 menit.");
  } else if (bestCat === "pelanggan_komplain") {
    followUps.push(
      entities.order_or_ticket_ids.length
        ? `Buka tiket prioritas CS untuk referensi ${entities.order_or_ticket_ids.join(", ")}.`
        : "Minta nomor pesanan/invoice dan bukti foto dari pelanggan via WhatsApp."
    );
    followUps.push("Berikan pembaruan status penyelesaian maksimal dalam 1x24 jam.");
  } else if (bestCat === "telemarketing") {
    followUps.push("Simpan log panggilan di arsip promosi (tidak perlu menghubungi balik).");
  } else {
    followUps.push("Konfirmasi ketersediaan layanan/stok dan rincian harga kepada calon pelanggan.");
    followUps.push("Kirim tautan konfirmasi pemesanan atau invoice awal via WhatsApp.");
  }

  const actionLabel =
    action === "blokir"
      ? "BLOKIR OTOMATIS"
      : action === "teruskan_manusia"
      ? "TERUSKAN KE MANUSIA"
      : "SCREENING AI";

  const whatsappSummary = [
    "*RINGKASAN PANGGILAN AI GATEWAY*",
    `• Penelepon: ${callerNumber || "Tidak diketahui"}`,
    `• Kategori: ${CATEGORY_LABELS[bestCat]} (\`${bestCat}\`)`,
    `• Skor Risiko: ${riskScore}/100`,
    `• Aksi: *${actionLabel}* (Antrean: \`${ROUTING_QUEUES[bestCat]}\`)`,
    `• Niat Penelepon: ${INTENT_TEMPLATES[bestCat]}`,
    "",
    "*Tindak Lanjut:*",
    ...followUps.map((f, i) => `${i + 1}. ${f}`),
  ].join("\n");

  return {
    screening: {
      category: bestCat,
      category_label: CATEGORY_LABELS[bestCat],
      risk_score: riskScore,
      recommended_action: action,
      routing_queue: ROUTING_QUEUES[bestCat],
      confidence,
      matched_indicators:
        indicators[bestCat].length > 0
          ? indicators[bestCat]
          : ["Tidak ada pola khusus; diarahkan ke penyaringan AI standar"],
      category_scores: scores,
      ai_voice_response: AI_VOICE_PROMPTS[bestCat],
      caller_number: callerNumber || "Tidak diketahui",
    },
    summary: {
      caller_intent: INTENT_TEMPLATES[bestCat],
      brief_summary: `[${CATEGORY_LABELS[bestCat]}] ${transcript.slice(0, 150)}`,
      entities,
      follow_up_actions: followUps,
      whatsapp_summary: whatsappSummary,
    },
  };
}

export async function analyzeCall(
  transcript: string,
  callerNumber: string
): Promise<{ data: CallAnalysis; source: "api" | "local" }> {
  const gatewayUrl = process.env.NEXT_PUBLIC_GATEWAY_URL?.replace(/\/$/, "");
  if (gatewayUrl) {
    try {
      const response = await fetch(`${gatewayUrl}/v1/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          transcript,
          caller_number: callerNumber || "Tidak diketahui",
        }),
      });
      if (response.ok) {
        const data = (await response.json()) as CallAnalysis;
        return { data, source: "api" };
      }
    } catch {
      // Fallback to local engine if Python gateway is offline
    }
  }
  return {
    data: analyzeCallLocally(transcript, callerNumber),
    source: "local",
  };
}
