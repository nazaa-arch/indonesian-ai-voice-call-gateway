"""Unit tests for CLI commands and stdlib HTTP API server."""

from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from voice_gateway.cli import main as cli_main
from voice_gateway.server import create_http_server

REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_CALLS_PATH = REPO_ROOT / "examples" / "sample_calls.json"


class TestCLI(unittest.TestCase):
    def test_cli_screen_json(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli_main(
                [
                    "screen",
                    "--caller",
                    "+6281299988877",
                    "--text",
                    "Tolong instal undangan.apk dan kirim kode OTP ya.",
                ]
            )
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["category"], "penipuan_otp_apk")
        self.assertEqual(payload["recommended_action"], "blokir")

    def test_cli_analyze_whatsapp_format(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli_main(
                [
                    "analyze",
                    "--caller",
                    "+6281122334455",
                    "--text",
                    "Saya komplain pesanan #INV-2026-4412 rusak, minta refund Rp 500.000.",
                    "--format",
                    "whatsapp",
                ]
            )
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("*RINGKASAN PANGGILAN AI GATEWAY*", text)
        self.assertIn("#INV-2026-4412", text)

    def test_cli_batch_on_sample_calls(self) -> None:
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli_main(["batch", "--file", str(SAMPLE_CALLS_PATH)])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["count"], 5)
        categories = [item["screening"]["category"] for item in payload["results"]]
        self.assertEqual(
            categories,
            [
                "penipuan_otp_apk",
                "telemarketing",
                "pelanggan_komplain",
                "pesanan_layanan",
                "darurat",
            ],
        )

    def test_cli_missing_file_returns_nonzero(self) -> None:
        err = io.StringIO()
        with redirect_stderr(err):
            code = cli_main(["batch", "--file", "nonexistent_calls_file.json"])
        self.assertEqual(code, 1)
        self.assertIn("Error:", err.getvalue())


class TestStdlibHTTPServer(unittest.TestCase):
    def setUp(self) -> None:
        self.server = create_http_server(host="127.0.0.1", port=0, verbose_logging=False)
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _post_json(self, path: str, body: dict) -> tuple[int, dict]:
        raw = json.dumps(body).encode("utf-8")
        req = Request(
            f"{self.base_url}{path}",
            data=raw,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_health_endpoint(self) -> None:
        with urlopen(f"{self.base_url}/health", timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode("utf-8"))
            self.assertEqual(data["status"], "ok")
            self.assertEqual(data["service"], "indonesian-ai-voice-call-gateway")

    def test_screen_and_analyze_endpoints(self) -> None:
        status, screen_data = self._post_json(
            "/v1/screen",
            {
                "caller_number": "+6281299988877",
                "transcript": "Tolong kirim kode OTP 6 digit dan instal resi.apk sekarang.",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(screen_data["category"], "penipuan_otp_apk")
        self.assertEqual(screen_data["recommended_action"], "blokir")

        status, analyze_data = self._post_json(
            "/v1/analyze",
            {
                "caller_number": "+6281377889900",
                "transcript": "Halo, mau booking servis AC 2 unit besok jam 10 pagi.",
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(analyze_data["screening"]["category"], "pesanan_layanan")
        self.assertIn("*RINGKASAN PANGGILAN AI GATEWAY*", analyze_data["summary"]["whatsapp_summary"])

    def test_batch_endpoint_and_validation_errors(self) -> None:
        sample_payload = json.loads(SAMPLE_CALLS_PATH.read_text(encoding="utf-8"))
        status, batch_data = self._post_json("/v1/batch", sample_payload)
        self.assertEqual(status, 200)
        self.assertEqual(batch_data["count"], 5)

        bad_status, bad_data = self._post_json("/v1/screen", {"transcript": ""})
        self.assertEqual(bad_status, 400)
        self.assertIn("error", bad_data)

        not_found_status, _ = self._post_json("/v1/unknown", {"transcript": "halo"})
        self.assertEqual(not_found_status, 404)


if __name__ == "__main__":
    unittest.main()
