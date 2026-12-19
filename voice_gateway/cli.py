"""Command-line interface for Indonesian AI Voice-Agent & Call Summary Gateway."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .screener import screen_call
from .server import create_http_server
from .summarizer import analyze_call, summarize_call


def _read_transcript_input(text: str | None, file_path: str | None) -> str:
    if text:
        return text.strip()
    if file_path:
        return Path(file_path).read_text(encoding="utf-8").strip()
    if not sys.stdin.isatty():
        return sys.stdin.read().strip()
    raise ValueError("Berikan transkrip melalui --text, --file, atau stdin.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="voice-gateway",
        description="Indonesian AI Voice-Agent & Call Summary Gateway CLI.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # screen
    p_screen = subparsers.add_parser("screen", help="Klasifikasi risiko & aksi panggilan Bahasa Indonesia.")
    p_screen.add_argument("--text", help="Transkrip panggilan Bahasa Indonesia.")
    p_screen.add_argument("--file", help="Path file teks berisi transkrip panggilan.")
    p_screen.add_argument("--caller", default="Tidak diketahui", help="Nomor telepon penelepon.")

    # summarize
    p_sum = subparsers.add_parser("summarize", help="Buat ringkasan, entitas, tindak lanjut, & format WhatsApp.")
    p_sum.add_argument("--text", help="Transkrip panggilan Bahasa Indonesia.")
    p_sum.add_argument("--file", help="Path file teks berisi transkrip panggilan.")
    p_sum.add_argument("--caller", default="Tidak diketahui", help="Nomor telepon penelepon.")
    p_sum.add_argument(
        "--format",
        choices=("json", "whatsapp"),
        default="json",
        help="Format keluaran (json atau whatsapp).",
    )

    # analyze
    p_analyze = subparsers.add_parser("analyze", help="Jalankan penyaringan + ringkasan panggilan lengkap.")
    p_analyze.add_argument("--text", help="Transkrip panggilan Bahasa Indonesia.")
    p_analyze.add_argument("--file", help="Path file teks berisi transkrip panggilan.")
    p_analyze.add_argument("--caller", default="Tidak diketahui", help="Nomor telepon penelepon.")
    p_analyze.add_argument(
        "--format",
        choices=("json", "whatsapp"),
        default="json",
        help="Format keluaran (json atau whatsapp).",
    )

    # batch
    p_batch = subparsers.add_parser("batch", help="Analisis batch dari file JSON berisi daftar panggilan.")
    p_batch.add_argument("--file", required=True, help="Path file JSON (array objek atau {'calls': [...]}).")

    # serve
    p_serve = subparsers.add_parser("serve", help="Jalankan HTTP API gateway (stdlib).")
    p_serve.add_argument("--host", default="127.0.0.1", help="Host binding (default: 127.0.0.1).")
    p_serve.add_argument("--port", type=int, default=8000, help="Port binding (default: 8000).")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "screen":
            transcript = _read_transcript_input(args.text, args.file)
            result = screen_call(transcript=transcript, caller_number=args.caller)
            print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.command == "summarize":
            transcript = _read_transcript_input(args.text, args.file)
            summary = summarize_call(transcript=transcript, caller_number=args.caller)
            if args.format == "whatsapp":
                print(summary.whatsapp_summary)
            else:
                print(json.dumps(summary.to_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.command == "analyze":
            transcript = _read_transcript_input(args.text, args.file)
            analysis = analyze_call(transcript=transcript, caller_number=args.caller)
            if args.format == "whatsapp":
                print(analysis.summary.whatsapp_summary)
            else:
                print(json.dumps(analysis.to_dict(), ensure_ascii=False, indent=2))
            return 0

        if args.command == "batch":
            raw = json.loads(Path(args.file).read_text(encoding="utf-8"))
            calls = raw["calls"] if isinstance(raw, dict) and "calls" in raw else raw
            if not isinstance(calls, list):
                raise ValueError("File batch harus berupa JSON array atau objek dengan kunci 'calls'.")

            output = []
            for idx, item in enumerate(calls):
                transcript = str(item.get("transcript", "")).strip()
                caller = str(item.get("caller_number") or "Tidak diketahui")
                call_id = item.get("id") or f"call-{idx + 1}"
                analysis = analyze_call(transcript=transcript, caller_number=caller).to_dict()
                output.append({"id": call_id, **analysis})

            print(json.dumps({"count": len(output), "results": output}, ensure_ascii=False, indent=2))
            return 0

        if args.command == "serve":
            server = create_http_server(host=args.host, port=args.port, verbose_logging=True)
            print(f"Indonesian AI Voice Gateway listening on http://{args.host}:{args.port}")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                print("\nServer stopped.")
            finally:
                server.server_close()
            return 0

    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
