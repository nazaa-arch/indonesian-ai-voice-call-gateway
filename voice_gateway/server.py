"""Stdlib HTTP JSON API server and optional FastAPI router adapter."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Any

from . import __version__
from .screener import screen_call
from .summarizer import analyze_call

try:
    from fastapi import APIRouter, FastAPI, HTTPException
    from pydantic import BaseModel

    FASTAPI_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency
    APIRouter = None  # type: ignore[assignment]
    FastAPI = None  # type: ignore[assignment]
    HTTPException = None  # type: ignore[assignment]
    BaseModel = None  # type: ignore[assignment]
    FASTAPI_AVAILABLE = False


def handle_screen_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and process a single `/v1/screen` request payload."""
    transcript = str(payload.get("transcript", "")).strip()
    if not transcript:
        raise ValueError("Field 'transcript' wajib diisi.")
    caller_number = str(payload.get("caller_number") or "Tidak diketahui")
    return screen_call(transcript=transcript, caller_number=caller_number).to_dict()


def handle_analyze_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and process a single `/v1/analyze` request payload."""
    transcript = str(payload.get("transcript", "")).strip()
    if not transcript:
        raise ValueError("Field 'transcript' wajib diisi.")
    caller_number = str(payload.get("caller_number") or "Tidak diketahui")
    return analyze_call(transcript=transcript, caller_number=caller_number).to_dict()


def handle_batch_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and process a `/v1/batch` request payload."""
    calls = payload.get("calls")
    if not isinstance(calls, list) or not calls:
        raise ValueError("Field 'calls' harus berupa array tidak kosong.")

    results: list[dict[str, Any]] = []
    for idx, item in enumerate(calls):
        if not isinstance(item, dict):
            raise ValueError(f"Item calls[{idx}] harus berupa objek JSON.")
        transcript = str(item.get("transcript", "")).strip()
        if not transcript:
            raise ValueError(f"Item calls[{idx}] wajib memiliki 'transcript'.")
        caller_number = str(item.get("caller_number") or "Tidak diketahui")
        call_id = item.get("id") or f"call-{idx + 1}"
        analysis = analyze_call(transcript=transcript, caller_number=caller_number).to_dict()
        results.append({"id": call_id, **analysis})

    return {"count": len(results), "results": results}


class VoiceGatewayRequestHandler(BaseHTTPRequestHandler):
    """Zero-dependency HTTP request handler for Indonesian AI Voice Gateway."""

    server_version = f"IndonesianVoiceGateway/{__version__}"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        """Silence default stderr access logs during programmatic/test runs."""
        if getattr(self.server, "verbose_logging", False):
            super().log_message(format, *args)

    def _send_json(self, status: int, body: dict[str, Any]) -> None:
        encoded = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(encoded)

    def _read_json_body(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            raise ValueError("Body JSON tidak boleh kosong.")
        raw = self.rfile.read(content_length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Format JSON tidak valid: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise ValueError("Payload JSON harus berupa objek.")
        return data

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:  # noqa: N802
        if self.path.rstrip("/") in ("", "/health"):
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "service": "indonesian-ai-voice-call-gateway",
                    "version": __version__,
                    "fastapi_available": FASTAPI_AVAILABLE,
                },
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint tidak ditemukan: {self.path}"})

    def do_POST(self) -> None:  # noqa: N802
        route = self.path.rstrip("/")
        try:
            payload = self._read_json_body()
            if route == "/v1/screen":
                result = handle_screen_payload(payload)
            elif route == "/v1/analyze":
                result = handle_analyze_payload(payload)
            elif route == "/v1/batch":
                result = handle_batch_payload(payload)
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint tidak ditemukan: {self.path}"})
                return
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.OK, result)


def create_http_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    verbose_logging: bool = False,
) -> ThreadingHTTPServer:
    """Create a stdlib ThreadingHTTPServer instance."""
    server = ThreadingHTTPServer((host, port), VoiceGatewayRequestHandler)
    setattr(server, "verbose_logging", verbose_logging)
    return server


def create_fastapi_router() -> Any:
    """Build an optional FastAPI APIRouter when FastAPI is installed."""
    if not FASTAPI_AVAILABLE:
        raise RuntimeError(
            "FastAPI tidak terpasang. Instal dengan `pip install -e '.[fastapi]'` atau gunakan stdlib server."
        )

    class CallRequest(BaseModel):  # type: ignore[misc, valid-type]
        transcript: str
        caller_number: str = "Tidak diketahui"

    class BatchCallRequest(BaseModel):  # type: ignore[misc, valid-type]
        calls: list[dict[str, Any]]

    router = APIRouter(prefix="/v1", tags=["voice-gateway"])

    @router.post("/screen")
    def screen_endpoint(req: CallRequest) -> dict[str, Any]:
        try:
            return handle_screen_payload(req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/analyze")
    def analyze_endpoint(req: CallRequest) -> dict[str, Any]:
        try:
            return handle_analyze_payload(req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/batch")
    def batch_endpoint(req: BatchCallRequest) -> dict[str, Any]:
        try:
            return handle_batch_payload(req.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return router


def create_fastapi_app() -> Any:
    """Build an optional FastAPI application with `/health` and `/v1/*` routes."""
    if not FASTAPI_AVAILABLE:
        raise RuntimeError(
            "FastAPI tidak terpasang. Instal dengan `pip install -e '.[fastapi]'` atau gunakan stdlib server."
        )

    app = FastAPI(
        title="Indonesian AI Voice-Agent & Call Summary Gateway",
        version=__version__,
    )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "indonesian-ai-voice-call-gateway",
            "version": __version__,
            "fastapi_available": True,
        }

    app.include_router(create_fastapi_router())
    return app
