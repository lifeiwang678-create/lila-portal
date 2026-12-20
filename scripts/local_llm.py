"""OpenAI-compatible local chat client and strict JSON action parsing."""
from __future__ import annotations
import ipaddress
import json
import os
import re
import urllib.parse
import urllib.error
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
        self.timeout = max(10, min(600, int(cfg.get("timeout_seconds", 240))))
        self.max_tokens = max(512, min(8192, int(cfg.get("max_tokens", 4096))))
        mode = str(os.environ.get("LILA_LLM_STRUCTURED_OUTPUT") or cfg.get("structured_output", "auto")).lower()
        if mode not in ("auto", "required", "off"):
            raise AgentError("structured_output must be auto, required or off.")
        self.structured_mode = mode
        self.schema_unavailable = False
        self.last_response = {}
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def ask(self, system, payload, schema=None, retry=False):
        use_schema = schema is not None and self.structured_mode != "off" and not self.schema_unavailable
        body = {"model": self.model, "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
            "temperature": 0.0 if schema else 0.2,
            "max_tokens": min(8192, int(self.max_tokens * (1.5 if retry else 1))),
            "stream": False}
        if use_schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "lila_agent_action", "strict": True, "schema": schema}}
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        req = urllib.request.Request(self.base + "/chat/completions",
            data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        try:
            with self.opener.open(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read(4_000_000))
            choice = data["choices"][0]
            msg = choice["message"]
            content = msg.get("content")
            # Do not use reasoning-only text as executable action.
            reasoning = msg.get("reasoning_content") or msg.get("reasoning") or ""
            self.last_response = {
                "finish_reason": choice.get("finish_reason"),
                "content": content if isinstance(content, str) else None,
                "reasoning_char_count": len(reasoning) if isinstance(reasoning, str) else None,
                "structured_output_requested": use_schema,
                "max_tokens": body["max_tokens"],
                "usage": {k: v for k, v in (data.get("usage") or {}).items()
                          if k in ("prompt_tokens", "completion_tokens", "total_tokens") and isinstance(v, int)}
            }
            if not isinstance(content, str):
                if schema is not None:
                    return ""  # bounded retry in decide(), with local diagnostics if still empty
                raise AgentError("Model returned no text.")
            return content
        except urllib.error.HTTPError as exc:
            if use_schema and self.structured_mode == "auto" and exc.code in (400, 422):
                self.schema_unavailable = True
                print(f"[LLM] Server rejected JSON schema (HTTP {exc.code}); trying prompt-only format.", flush=True)
                return self.ask(system, payload, schema=schema, retry=retry)
            raise AgentError(f"Local HTTP {exc.code}; check model/server configuration.") from exc
        except AgentError:
            raise
        except Exception as exc:
            raise AgentError(f"Local model request failed ({type(exc).__name__}); check model ID, service, token and context length.") from exc

    def ask_action(self, system, payload, schema, retry=False):
        return self.ask(system, payload, schema=schema, retry=retry)

    def save_format_failure(self, error):
        try:
            dest = private_path(HOME / "reports" / "last_model_response.json")
            write_json(dest, {**self.last_response, "error": str(error)})
            return str(dest)
        except (OSError, AgentError):
            return None


def no_duplicate_keys(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key")
        obj[key] = val
    return obj


def parse_action(raw):
    if not isinstance(raw, str) or not raw.strip():
        raise AgentError("Empty final model content (possibly reasoning or output length limit).")
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.S | re.I).strip()
    # A reasoning template may include a closing tag without an opening one.
    if re.search(r"<think>", text, flags=re.I):
        raise AgentError("Incomplete reasoning block; no action executed.")
    text = re.split(r"</think>", text, flags=re.I)[-1].strip()
    decoder = json.JSONDecoder(object_pairs_hook=no_duplicate_keys)
    try:
        result = decoder.decode(text)
    except ValueError:
        # Accept a unique complete top-level JSON object surrounded by prose/code fences.
        # Never repair truncated JSON or choose between multiple objects.
        found = []
        pos = 0
        while pos < len(text):
            if text[pos] not in "{[":
                pos += 1
                continue
            try:
                item, end = decoder.raw_decode(text, pos)
            except ValueError:
                # Refuse malformed leading objects instead of extracting their nested contents.
                raise AgentError("Malformed JSON action; no action executed.")
            found.append(item)
            pos = end
        if len(found) != 1:
            raise AgentError("Expected one unambiguous complete JSON action; no action executed.")
        result = found[0]
    if not isinstance(result, dict) or not isinstance(result.get("action"), str):
        raise AgentError("Missing action field.")
    return result


def action_schema(kind, allowed):
    props = {"action": {"type": "string", "enum": list(allowed)},
             "query": {"type": "string"}}
    if kind == "paper":
        props["recommendations"] = {"type": "array", "items": {
            "type": "object", "properties": {"id": {"type": "string"}, "reason": {"type": "string"}},
            "required": ["id", "reason"], "additionalProperties": False}}
    elif kind == "knowledge":
        props.update({"answer": {"type": "string"}, "citations": {"type": "array", "items": {"type": "string"}}})
    return {"type": "object", "properties": props, "required": list(props),
            "additionalProperties": False}


def decide(client, system, payload, schema=None):
    # Client-side actions remain verified even if grammar is unavailable.
    for attempt in range(2):
        request = payload if not attempt else {**payload, "format_retry": "Return one complete JSON object only. No analysis or Markdown."}
        if hasattr(client, "ask_action"):
            raw = client.ask_action(system, request, schema, retry=bool(attempt))
        else:
            raw = client.ask(system, request)
        try:
            obj = parse_action(raw)
            if schema and obj["action"] not in schema["properties"]["action"]["enum"]:
                raise AgentError("Action not allowed at this step.")
            return obj
        except AgentError as exc:
            if not attempt:
                print("[LLM] Invalid action format; retrying once.", flush=True)
                continue
            location = client.save_format_failure(exc) if hasattr(client, "save_format_failure") else None
            if location:
                raise AgentError(f"{exc} Private diagnostic saved: {location}") from exc
            raise


def field(obj, name, max_len=500):
    val = obj.get(name)
    if not isinstance(val, str) or not val.strip() or len(val) > max_len:
        raise AgentError(f"Invalid action field: {name}")
    return val.strip()
