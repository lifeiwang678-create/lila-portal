"""LILA Knowledge Agent web pilot. Local by default; explicit TLS-only sharing."""
from __future__ import annotations

import argparse
import base64
import binascii
import getpass
import hmac
import ipaddress
import json
import re
import threading
from pathlib import Path
from typing import Callable

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from local_llm import AgentError, LocalClient, no_duplicate_keys
from local_knowledge import build_corpus
from lila_local_agent import knowledge_agent
from knowledge_fast import fast_knowledge, failure_reason, retrieve_evidence

UI = Path(__file__).resolve().parent / "knowledge_web"
BODY_LIMIT = 8192
QUESTION_LIMIT = 1800

class WebClient(LocalClient):
    """Do not persist model diagnostics for shared web users."""
    def save_format_failure(self, error):
        return None

def create_app(*, origin: str, docs: list, warnings: list, answer: Callable,
               shared: bool = False, password: str | None = None, strategy: str = "agent") -> FastAPI:
    """Same-origin web app; answer callback receives only question, docs, warnings."""
    if shared and (not origin.startswith("https://") or not password or len(password) < 16):
        raise ValueError("Shared mode requires HTTPS and a passphrase of at least 16 characters.")
    app = FastAPI(title="LILA Knowledge Agent", docs_url=None, redoc_url=None, openapi_url=None)
    host = origin.split("://", 1)[1]
    busy = threading.Lock()
    credentials = ("lila:" + password).encode("utf-8") if shared else None

    def result(status, message, headers=None):
        return JSONResponse({"error": message}, status_code=status, headers=headers)

    def security_headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'self' data:; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'"
        )
        return response

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.headers.get("host", "").lower() != host.lower():
            return security_headers(result(400, "Unexpected host. Open the exact configured URL."))
        if shared:
            value = request.headers.get("authorization", "")
            ok = False
            if value.startswith("Basic ") and len(value) <= 2048:
                try:
                    supplied = base64.b64decode(value[6:], validate=True)
                    ok = hmac.compare_digest(supplied, credentials)
                except (ValueError, binascii.Error):
                    pass
            if not ok:
                # Never echo the password or requested document details.
                return security_headers(result(401, "Authorized lab members only.", {
                    "WWW-Authenticate": 'Basic realm="LILA Knowledge Agent", charset="UTF-8"'
                }))
        if request.method == "POST":
            if request.headers.get("origin") != origin:
                return security_headers(result(403, "Only requests from this web page are allowed."))
            if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
                return security_headers(result(415, "Expected JSON."))
            length = request.headers.get("content-length")
            if length is not None:
                try:
                    n = int(length)
                    if n < 0 or n > BODY_LIMIT:
                        return security_headers(result(413, "Question is too long."))
                except ValueError:
                    return security_headers(result(400, "Invalid request length."))
        return security_headers(await call_next(request))

    @app.get("/")
    async def index():
        return HTMLResponse((UI / "index.html").read_text(encoding="utf-8"))

    @app.get("/app.js")
    async def js():
        return Response((UI / "app.js").read_text(encoding="utf-8"), media_type="application/javascript")

    @app.get("/style.css")
    async def css():
        return Response((UI / "style.css").read_text(encoding="utf-8"), media_type="text/css")

    @app.get("/api/status")
    async def status():
        return {"mode": "shared" if shared else "local", "chunks": len(docs),
                "extraction_warning_count": len(warnings), "busy": busy.locked(), "strategy": strategy}

    async def parse_question(request: Request):
        raw = bytearray()
        try:
            async for part in request.stream():
                if len(raw) + len(part) > BODY_LIMIT:
                    return result(413, "Question is too long.")
                raw.extend(part)
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicate_keys)
        except Exception:
            return result(400, "Invalid request.")
        # The browser cannot select roots, models, files, arbitrary actions or URLs.
        if not isinstance(data, dict) or set(data) != {"question"}:
            return result(400, "Only a question is accepted.")
        question = data["question"]
        if not isinstance(question, str) or not question.strip() or len(question) > QUESTION_LIMIT:
            return result(400, "Enter a question of 1–1800 characters.")
        return question.strip()

    @app.post("/api/evidence")
    async def evidence(request: Request):
        question = await parse_question(request)
        if isinstance(question, Response):
            return question
        selected, queries = await run_in_threadpool(retrieve_evidence, docs, question)
        return {"sources": [{k:x[k] for k in ("id","source","locator","text")} for x in selected],
                "search_count":len(queries)}

    @app.post("/api/ask")
    async def ask(request: Request):
        question = await parse_question(request)
        if isinstance(question, Response):
            return question
        if not busy.acquire(blocking=False):
            return result(429, "Another question is running. Please try again after it finishes.")

        # Release inside the worker, even when the browser disconnects. No parallel GPU jobs.
        def run():
            try:
                report = answer(question.strip(), docs, warnings)
                # Expose only locally validated evidence and the answer; no config/absolute path/trace.
                sources = [{
                    "id": x["id"], "source": x["source"],
                    "locator": x["locator"], "text": x["text"]
                } for x in report["sources"]]
                return {"answer": report["answer"], "sources": sources,
                        "status": report.get("status", "answered"),
                        "diagnostic": report.get("diagnostic", ""),
                        "strategy": report.get("strategy", strategy),
                        "model_calls": report.get("model_calls"),
                        "search_count": sum(t.get("action") == "search_documents" for t in report["trace"]),
                        "extraction_warning_count": len(warnings)}
            finally:
                busy.release()

        try:
            data = await run_in_threadpool(run)
            return JSONResponse(data)
        except Exception as exc:
            # Log only a safe classification, never private paths or model output.
            reason = failure_reason(exc)
            print(f"[Web] Knowledge request failed ({reason}).", flush=True)
            return result(502, "The Knowledge Agent could not finish (" + reason + "). Try fast mode.")

    return app


def plan(args):
    if not (1 <= args.port <= 65535):
        raise ValueError("Port must be between 1 and 65535.")
    if not args.share:
        if args.bind != "127.0.0.1" or args.web_host or args.tls_cert or args.tls_key or args.approved_shared_corpus:
            raise ValueError("Local mode is loopback only. Use explicit shared mode for a lab-approved TLS service.")
        return "http://127.0.0.1" if args.port == 80 else f"http://127.0.0.1:{args.port}"
    if not args.approved_shared_corpus:
        raise ValueError("Shared mode requires a manually reviewed corpus and --approved-shared-corpus.")
    try:
        ip = ipaddress.IPv4Address(args.bind)
    except ValueError as exc:
        raise ValueError("Use the explicit private IPv4 address of the approved host.") from exc
    if not any(ip in ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError("Shared mode requires an explicit private LAN IPv4 address, not 0.0.0.0.")
    for item in (args.tls_cert, args.tls_key):
        if not item or not Path(item).is_file():
            raise ValueError("Shared mode requires approved certificate and key files.")
    # A lab DNS name may be used if it matches the cert; no arbitrary URL is accepted.
    public_host = (args.web_host or args.bind).lower()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.\-]{0,252}", public_host):
        raise ValueError("--web-host must be a host name, not a URL.")
    if args.port == 443:
        return f"https://{public_host}"
    return f"https://{public_host}:{args.port}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, action="append", help="Approved document directory (repeatable)")
    p.add_argument("--config", help="Existing private local model config (outside Git)")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--mode", choices=("fast", "agent"), default="fast",
                   help="fast: one model request; agent: original multi-round search")
    p.add_argument("--bind", default="127.0.0.1")
    p.add_argument("--share", action="store_true")
    p.add_argument("--approved-shared-corpus", action="store_true",
                   help="Confirm all indexed documents are approved for the shared audience")
    p.add_argument("--web-host", help="Lab DNS name matching the TLS certificate")
    p.add_argument("--tls-cert", help="Admin-approved PEM certificate chain (outside Git)")
    p.add_argument("--tls-key", help="Admin-approved private key (outside Git)")
    args = p.parse_args()
    try:
        from local_llm import private_path
        origin = plan(args)
        if args.share:
            private_path(args.tls_cert)
            private_path(args.tls_key)
            print("Shared mode: confirm every document is approved for every authenticated user.", flush=True)
            password = getpass.getpass("Create/enter shared passphrase (minimum 16 characters): ")
            if len(password) < 16 or len(password) > 256 or password != getpass.getpass("Confirm passphrase: "):
                raise ValueError("Passphrase mismatch or invalid length.")
        else:
            password = None
        client = WebClient(args.config)
        print("Building an in-memory document index; please wait.", flush=True)
        docs, warnings = build_corpus(args.root, include_confidential=False)
        print(f"Indexed {len(docs)} text chunks; {len(warnings)} extraction warnings.", flush=True)
        runner = fast_knowledge if args.mode == "fast" else knowledge_agent
        print(f"V19 · Knowledge mode: {args.mode}", flush=True)
        app = create_app(origin=origin, docs=docs, warnings=warnings,
                         answer=lambda q, d, w: runner(client, q, d, w),
                         shared=args.share, password=password, strategy=args.mode)
        print(f"Open {origin}/ in a browser. Press Ctrl+C to stop.", flush=True)
        if args.share:
            print("Username: lila. Share the passphrase privately only with authorized members.", flush=True)
        import uvicorn
        uvicorn.run(app, host=args.bind, port=args.port, ssl_certfile=args.tls_cert,
                    ssl_keyfile=args.tls_key, access_log=False, proxy_headers=False,
                    limit_concurrency=16, timeout_keep_alive=5, log_level="warning")
    except (AgentError, OSError, ValueError) as exc:
        # Startup terminal is private to the host operator.
        print(f"STOP: {exc}", flush=True)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
