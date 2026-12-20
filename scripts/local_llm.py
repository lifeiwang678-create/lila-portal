"""OpenAI-compatible local chat client and strict JSON action parsing."""
from __future__ import annotations
import ipaddress
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
HOME = (Path.home() / ".lila-agent").resolve()

class AgentError(Exception):
    pass

def private_path(path):
    p = Path(path).expanduser().resolve()
    if p == REPO or REPO in p.parents:
        raise AgentError("Private config/results must be outside the Git repository.")
    return p

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)

def validate_endpoint(value):
    p = urllib.parse.urlsplit(value.rstrip("/"))
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.query or p.fragment:
        raise AgentError("Use a local HTTP(S) base URL without credentials or query.")
    if p.hostname != "localhost":
        try:
            addr = ipaddress.ip_address(p.hostname)
        except ValueError as exc:
            raise AgentError("Use localhost or an explicit private LAN IP.") from exc
        local = addr.is_loopback or any(addr in ipaddress.ip_network(x) for x in (
            "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7"))
        if not local:
            raise AgentError("Public model endpoints are blocked.")
    if not p.path.rstrip("/").endswith("/v1"):
        raise AgentError("API base URL must end in /v1.")
    return value.rstrip("/")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AgentError("Model endpoint redirected; check local service.")

class LocalClient:
    def __init__(self, config=None):
        path = private_path(config or HOME / "config.json")
        cfg = read_json(path) if path.exists() else {}
        self.base = validate_endpoint(os.environ.get("LILA_LLM_BASE_URL") or cfg.get("base_url") or "http://127.0.0.1:8000/v1")
        self.model = os.environ.get("LILA_LLM_MODEL") or cfg.get("model", "")
        if not isinstance(self.model, str) or not self.model.strip() or self.model.startswith("YOUR_"):
            raise AgentError("Set LILA_LLM_MODEL to the exact served model ID.")
        self.key = os.environ.get("LILA_LLM_API_KEY") or cfg.get("api_key") or ""
        self.timeout = max(10, min(300, int(cfg.get("timeout_seconds", 120))))
        self.max_tokens = max(512, min(4096, int(cfg.get("max_tokens", 1800))))
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def ask(self, system, payload):
        body = {"model": self.model, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            "temperature": 0.2, "max_tokens": self.max_tokens, "stream": False}
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        req = urllib.request.Request(self.base + "/chat/completions",
            data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read(4_000_000))
            content = data["choices"][0]["message"]["content"]
            if not isinstance(content, str):
                raise AgentError("Model returned no text.")
            return content
        except AgentError:
            raise
        except Exception as exc:
            raise AgentError(f"Local model request failed ({type(exc).__name__}); check model ID, service, token and context length.") from exc

def parse_action(raw):
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.S).strip()
    fence = chr(96) * 3
    if text.startswith(fence) and text.endswith(fence):
        text = text[3:-3].strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        result = json.loads(text)
    except (TypeError, ValueError) as exc:
        raise AgentError("Expected exactly one JSON action; no action executed.") from exc
    if not isinstance(result, dict) or not isinstance(result.get("action"), str):
        raise AgentError("Missing action field.")
    return result

def decide(client, system, payload):
    for attempt in range(2):
        raw = client.ask(system, payload if not attempt else {**payload, "format_retry": "Return one valid JSON object only."})
        try:
            return parse_action(raw)
        except AgentError:
            if attempt:
                raise

def field(obj, name, max_len=500):
    val = obj.get(name)
    if not isinstance(val, str) or not val.strip() or len(val) > max_len:
        raise AgentError(f"Invalid action field: {name}")
    return val.strip()
