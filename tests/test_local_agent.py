import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from local_llm import AgentError, LocalClient, validate_endpoint, parse_action, private_path, REPO, action_schema, decide
from local_knowledge import build_corpus, retrieve
from lila_local_agent import paper_agent, knowledge_agent, public_projection

class FakeModel:
    def __init__(self, *actions):
        self.actions = iter(actions)
        self.last = None
        self.calls = []
    def ask(self, system, payload):
        self.calls.append(payload)
        action = next(self.actions, self.last)
        self.last = action
        return action if isinstance(action, str) else json.dumps(action)

def arxiv(query, n):
    return [
        {"arxivId": "2612.12345", "title": "Wearables and longitudinal models", "date": "2026-12-10", "abstract": "A study of missing wearable observations."},
        {"arxivId": "2612.54321", "title": "Existing paper", "date": "2026-12-09", "abstract": "Already indexed."}
    ]

def search_action(query="abs:wearable AND abs:uncertainty"):
    return {"action": "search_arxiv", "query": query}

class AgentTests(unittest.TestCase):
    def test_local_only(self):
        self.assertEqual(validate_endpoint("http://127.0.0.1:8000/v1/"), "http://127.0.0.1:8000/v1")
        self.assertEqual(validate_endpoint("http://192.168.0.100:8000/v1"), "http://192.168.0.100:8000/v1")
        for value in ["https://api.example.com/v1", "http://8.8.8.8/v1", "http://localhost:8000/", "http://user:pw@localhost/v1"]:
            with self.assertRaises(AgentError):
                validate_endpoint(value)

    def test_private_path(self):
        with self.assertRaises(AgentError):
            private_path(REPO / "secret.json")

    def test_json(self):
        self.assertEqual(parse_action('<think>reasoning</think>{"action":"finish"}')["action"], "finish")
        with self.assertRaises(AgentError):
            parse_action("not JSON")

    def test_format_variations(self):
        for raw in [
            'Here is my action:\n' + chr(96)*3 + 'json\n{"action":"finish","query":""}\n' + chr(96)*3,
            'Reasoning before closing tag</think>{"action":"finish"}',
            '{"action":"finish","query":""}'
        ]:
            self.assertEqual(parse_action(raw)["action"], "finish")
        for raw in ['{"action":"finish"} {"action":"search_arxiv"}',
                    '{"action":"finish","action":"search_arxiv"}',
                    '<think>{"action":"finish"}', '{"action":']:
            with self.assertRaises(AgentError):
                parse_action(raw)

    def test_structured_request_and_fallback(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.server.received.append(body)
                if self.server.reject_schema and "response_format" in body:
                    payload = b'{"error":"unsupported format"}'
                    self.send_response(400)
                else:
                    payload = json.dumps({"choices": [{"finish_reason":"stop", "message":{"content":json.dumps({"action":"finish","query":""})}}]}).encode()
                    self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            def log_message(self, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Handler)
        server.received=[]; server.reject_schema=False
        thread=threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{
                "LILA_LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "LILA_LLM_MODEL":"mock", "LILA_LLM_STRUCTURED_OUTPUT":"auto"}):
                c=LocalClient(Path(tmp)/"config.json")
                schema=action_schema("check", ["finish"])
                self.assertEqual(decide(c, "system", {}, schema)["action"], "finish")
                self.assertEqual(server.received[0]["response_format"]["type"], "json_schema")
                self.assertTrue(c.last_response["structured_output_requested"])
                server.reject_schema=True
                self.assertEqual(decide(c, "system", {}, schema)["action"], "finish")
                self.assertTrue(c.schema_unavailable)
                self.assertNotIn("response_format",server.received[-1])
                self.assertFalse(c.last_response["structured_output_requested"])
        finally:
            server.shutdown(); server.server_close(); thread.join()

    def test_invalid_response_diagnostic(self):
        class BadClient(FakeModel):
            def ask_action(self, system, payload, schema, retry=False):
                return "not JSON"
            def save_format_failure(self, error):
                self.saved = str(error)
                return "private diagnostic"
        c=BadClient()
        with self.assertRaisesRegex(AgentError, "Private diagnostic saved"):
            decide(c, "system", {}, action_schema("check", ["finish"]))
        self.assertTrue(c.saved)

    def test_model_directed_search(self):
        model = FakeModel(search_action(), search_action("ti:wearable AND abs:agent"),
                          {"action": "finish", "recommendations": [{"id": "2612.12345", "reason": "Relevant to missing wearable observations; abstract only."}]})
        report = paper_agent(model, "public topic", arxiv, [{"title": "Existing paper"}], delay=0)
        self.assertEqual(report["search_count"], 2)
        self.assertEqual(report["candidate_count"], 1)
        self.assertEqual(len(report["recommendations"]), 1)
        self.assertEqual(report["status"], "pending_review")
        self.assertEqual(len(model.calls), 3)
        public = public_projection(report)
        self.assertEqual(public["status"], "human_approved")
        self.assertNotIn("goal", public)
        self.assertNotIn("trace", public)
        self.assertNotIn("abstract", public["recommendations"][0])

    def test_block_fake_id(self):
        model = FakeModel(search_action(), {"action": "finish", "recommendations": [{"id": "2612.99999", "reason": "invented"}]})
        with self.assertRaises(AgentError):
            paper_agent(model, "public", arxiv, [], delay=0)

    def test_block_unapproved_tool(self):
        model = FakeModel({"action": "shell", "command": "dir"})
        with self.assertRaises(AgentError):
            paper_agent(model, "public", arxiv, [], delay=0)

    def test_budget(self):
        model = FakeModel(*[search_action(f"abs:keyword{i}") for i in range(4)])
        with self.assertRaises(AgentError):
            paper_agent(model, "public", arxiv, [], delay=0)

    def test_no_knowledge_export(self):
        with self.assertRaises(AgentError):
            public_projection({"kind": "knowledge", "status": "pending_review", "answer": "private"})

    def test_knowledge_retrieval_and_citations(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "Overview.txt").write_text("LILA is a longitudinal research framework with an imperfection-aware policy gate.", encoding="utf-8")
            (p / "03_HiLab_Confidential").mkdir()
            (p / "03_HiLab_Confidential" / "internal.txt").write_text("Private confidential test document should not be retrieved.", encoding="utf-8")
            (p / "99_Archive").mkdir()
            (p / "99_Archive" / "old.txt").write_text("Old archived material excluded from active corpus.", encoding="utf-8")
            docs, warnings = build_corpus([p])
            self.assertEqual(len(docs), 1)
            self.assertEqual(docs[0]["source"], "Overview.txt")
            self.assertEqual(retrieve(docs, "LILA policy gate")[0]["id"], "D1")
            model = FakeModel({"action": "search_documents", "query": "LILA policy gate"},
                {"action": "finish", "answer": "LILA uses a policy gate [D1].", "citations": ["D1"]})
            report = knowledge_agent(model, "What is LILA?", docs, warnings)
            self.assertEqual(report["sources"][0]["source"], "Overview.txt")
            with self.assertRaises(AgentError):
                knowledge_agent(FakeModel({"action": "search_documents", "query": "LILA"},
                  {"action": "finish", "answer": "Invented [D99]", "citations": ["D99"]}), "LILA?", docs, [])

    def test_real_http_client_with_mock_local_server(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.server.received = (self.path, body)
                payload = json.dumps({"choices": [{"message": {"content": "OK"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            def log_message(self, *args):
                pass
        server = HTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "LILA_LLM_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "LILA_LLM_MODEL": "mock-test-model", "LILA_LLM_API_KEY": ""}):
                c = LocalClient(Path(tmp) / "config.json")
                self.assertEqual(c.ask("test", {"payload": "hello"}), "OK")
                self.assertEqual(server.received[0], "/v1/chat/completions")
                self.assertEqual(server.received[1]["model"], "mock-test-model")
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

if __name__ == "__main__":
    unittest.main()
