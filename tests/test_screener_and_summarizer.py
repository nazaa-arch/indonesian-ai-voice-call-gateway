"""Unit tests for Bahasa Indonesia call screener and call summarizer."""

from __future__ import annotations

import unittest

from voice_gateway.screener import (
    ACTION_BLOCK,
    ACTION_ESCALATE_HUMAN,
    ACTION_SCREEN_AI,
    screen_call,
)
from voice_gateway.summarizer import analyze_call, extract_entities, summarize_call


class TestCallScreener(unittest.TestCase):
    def test_detects_otp_and_apk_scam(self) -> None:
        transcript = (
            "Halo Pak, saya dari kurir JNE. Paket Anda tertahan. "
            "Tolong instal file resi_paket.apk lalu kirim kode OTP 6 digit sekarang juga."
        )
        result = screen_call(transcript, caller_number="+6281299988877")
        self.assertEqual(result.category, "penipuan_otp_apk")
        self.assertEqual(result.recommended_action, ACTION_BLOCK)
        self.assertGreaterEqual(result.risk_score, 80)
        self.assertEqual(result.routing_queue, "security_blacklist")
        self.assertTrue(len(result.matched_indicators) >= 2)

    def test_detects_telemarketing(self) -> None:
        transcript = (
            "Selamat siang Bapak/Ibu, ini penawaran khusus kartu kredit bebas iuran tahunan "
            "dengan limit hingga Rp 50 juta dan cicilan 0%. Hanya butuh 2 menit."
        )
        result = screen_call(transcript, caller_number="+622150998811")
        self.assertEqual(result.category, "telemarketing")
        self.assertEqual(result.recommended_action, ACTION_SCREEN_AI)
        self.assertGreaterEqual(result.risk_score, 40)
        self.assertEqual(result.routing_queue, "ai_voicemail_promo")

    def test_detects_customer_complaint(self) -> None:
        transcript = (
            "Siang Mbak, saya mau komplain untuk pesanan #INV-2026-4412. "
            "Barang sampai tapi layarnya retak. Saya minta refund Rp 1.250.000."
        )
        result = screen_call(transcript, caller_number="+6281122334455")
        self.assertEqual(result.category, "pelanggan_komplain")
        self.assertEqual(result.recommended_action, ACTION_ESCALATE_HUMAN)
        self.assertEqual(result.routing_queue, "cs_priority_queue")

    def test_detects_service_order_and_ai_screening(self) -> None:
        transcript = (
            "Halo Kak, saya mau pesan layanan cuci AC 3 unit. "
            "Bisa booking jadwal teknisi untuk besok jam 10 pagi? Harga berapa ya?"
        )
        result = screen_call(transcript, caller_number="+6281377889900")
        self.assertEqual(result.category, "pesanan_layanan")
        self.assertEqual(result.recommended_action, ACTION_SCREEN_AI)
        self.assertLessEqual(result.risk_score, 35)
        self.assertEqual(result.routing_queue, "sales_booking_desk")

    def test_service_order_escalates_when_caller_requests_human(self) -> None:
        transcript = (
            "Halo, saya mau pesan paket berlangganan kantor dan butuh penawaran korporat. "
            "Bisa bicara dengan admin?"
        )
        result = screen_call(transcript, caller_number="+6281377889901")
        self.assertEqual(result.category, "pesanan_layanan")
        self.assertEqual(result.recommended_action, ACTION_ESCALATE_HUMAN)

    def test_detects_emergency_call(self) -> None:
        transcript = (
            "Halo tolong cepat, kondisi darurat! Kartu ATM BCA saya hilang dan "
            "saldo saya terkuras Rp 8.500.000 barusan. Butuh bantuan sekarang!"
        )
        result = screen_call(transcript, caller_number="+6281700011223")
        self.assertEqual(result.category, "darurat")
        self.assertEqual(result.recommended_action, ACTION_ESCALATE_HUMAN)
        self.assertGreaterEqual(result.risk_score, 75)
        self.assertEqual(result.routing_queue, "emergency_hotline")


class TestCallSummarizer(unittest.TestCase):
    def test_extracts_entities_and_builds_whatsapp_summary(self) -> None:
        transcript = (
            "Siang Mbak, saya mau komplain pesanan #INV-2026-4412 yang dikirim JNE. "
            "Barang rusak dan saya minta refund Rp 1.250.000 besok jam 10 pagi."
        )
        analysis = analyze_call(transcript, caller_number="+6281122334455")
        entities = analysis.summary.entities

        self.assertIn("+6281122334455", entities["phone_numbers"])
        self.assertIn("#INV-2026-4412", entities["order_or_ticket_ids"])
        self.assertTrue(any("1.250.000" in amount for amount in entities["amounts"]))
        self.assertTrue(any("besok" in sched.lower() for sched in entities["schedules"]))
        self.assertIn("JNE", entities["organizations_mentioned"])

        wa = analysis.summary.whatsapp_summary
        self.assertIn("*RINGKASAN PANGGILAN AI GATEWAY*", wa)
        self.assertIn("TERUSKAN KE MANUSIA", wa)
        self.assertIn("#INV-2026-4412", wa)
        self.assertTrue(len(analysis.summary.follow_up_actions) >= 2)

    def test_extracts_suspicious_apk_artifact(self) -> None:
        entities = extract_entities(
            "Tolong instal resi_paket.apk atau klik https://cek-resi.xyz sekarang.",
            caller_number="+6281299988877",
        )
        self.assertIn("resi_paket.apk", entities["suspicious_links_or_apk"])
        self.assertIn("https://cek-resi.xyz", entities["suspicious_links_or_apk"])

    def test_summarize_call_standalone(self) -> None:
        summary = summarize_call(
            "Halo, mau booking servis AC besok jam 9 pagi.",
            caller_number="+6281300001111",
        )
        self.assertIn("pemesanan", summary.caller_intent.lower())
        self.assertIn("*Tindak Lanjut:*", summary.whatsapp_summary)


if __name__ == "__main__":
    unittest.main()
