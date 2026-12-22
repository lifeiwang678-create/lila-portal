"""Offline test of the V18 HTTP boundary and actual V16 retrieval/agent loop."""
import base64
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    from fastapi.testclient import TestClient
    from lila_web_server import create_app, plan
except ImportError:
    TestClient = None
from lila_local_agent import knowledge_agent
from local_knowledge import build_corpus

ORIGIN = "http://127.0.0.1:8765"
SHARED = "https://lab-host.example:8765"
PASS = "example-only-not-a-real-password"

class FakeModel:
    """Deterministic action responses; no GPU, NAS or network."""
    def ask(self, system, payload):
        if payload["step"] == 1:
            return json.dumps({"action":"search_documents","query":"Longitudinal LILA","answer":"","citations":[]})
        cid = payload["evidence"][0]["id"]
        return json.dumps({"action":"finish","query":"","answer":f"LILA 文档中包含纵向研究 [{cid}]。","citations":[cid]},ensure_ascii=False)

@unittest.skipIf(TestClient is None, "Install requirements-knowledge-web.txt and httpx to run web tests")
class WebTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root/"core.txt").write_text("LILA Longitudinal research uses accumulated observations and experience.", encoding="utf-8")
        (root/"Confidential").mkdir()
        (root/"Confidential"/"secret.txt").write_text("Confidential test must not appear in index.",encoding="utf-8")
        self.docs, self.warnings = build_corpus([root])
        self.assertEqual(len(self.docs),1)
        self.fn=lambda q,d,w: knowledge_agent(FakeModel(),q,d,w)
        self.app=create_app(origin=ORIGIN,docs=self.docs,warnings=self.warnings,answer=self.fn)
        self.client=TestClient(self.app,base_url=ORIGIN)
    def ask(self, **kw):
        return self.client.post("/api/ask",headers={"Origin":ORIGIN},**kw)
    def test_retrieval_and_citations(self):
        r=self.ask(json={"question":"中文介绍 LILA"})
        self.assertEqual(r.status_code,200)
        body=r.json()
        self.assertIn("[D1]",body["answer"])
        self.assertEqual(body["sources"][0]["source"],"core.txt")
        self.assertIn("text",body["sources"][0]["locator"])
        self.assertEqual(body["search_count"],1)
        self.assertNotIn("trace",body)
        self.assertEqual(r.headers["cache-control"],"no-store")
    def test_static_and_status(self):
        for path in ("/","/app.js","/style.css","/api/status"):
            r=self.client.get(path)
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.headers["x-content-type-options"],"nosniff")
        self.assertEqual(self.client.get("/api/status").json()["chunks"],1)
        self.assertEqual(self.client.get("/docs").status_code,404)
        self.assertEqual(self.client.get("/data/projects.json").status_code,404)
    def test_host_origin_and_body(self):
        self.assertEqual(self.client.get("/api/status",headers={"Host":"untrusted.test"}).status_code,400)
        self.assertEqual(self.client.post("/api/ask",headers={"Origin":"https://untrusted.test"},json={"question":"x"}).status_code,403)
        self.assertEqual(self.ask(json={"question":"x","root":"/"}).status_code,400)
        self.assertEqual(self.ask(json={"question":"a"*1801}).status_code,400)
        self.assertEqual(self.ask(json={"question":"a"*9000}).status_code,413)
        self.assertEqual(self.client.post("/api/ask",headers={"Origin":ORIGIN,"Content-Type":"application/json"},content='{"question":"x","question":"y"}').status_code,400)
    def test_shared_auth(self):
        app=create_app(origin=SHARED,docs=self.docs,warnings=self.warnings,answer=self.fn,shared=True,password=PASS)
        with TestClient(app,base_url=SHARED) as client:
            self.assertEqual(client.get("/").status_code,401)
            self.assertEqual(client.get("/api/status").status_code,401)
            self.assertEqual(client.post("/api/ask",headers={"Origin":SHARED},json={"question":"x"}).status_code,401)
            auth={"Authorization":"Basic "+base64.b64encode(("lila:"+PASS).encode()).decode(),"Origin":SHARED}
            self.assertEqual(client.get("/api/status",headers=auth).json()["mode"],"shared")
            self.assertEqual(client.post("/api/ask",headers=auth,json={"question":"x"}).status_code,200)
        with self.assertRaises(ValueError):
            create_app(origin=ORIGIN,docs=self.docs,warnings=[],answer=self.fn,shared=True,password=PASS)
    def test_mode_guards(self):
        defaults=dict(port=8765,bind="127.0.0.1",web_host=None,tls_cert=None,tls_key=None,share=False,approved_shared_corpus=False)
        self.assertEqual(plan(SimpleNamespace(**defaults)),ORIGIN)
        for override in ({"bind":"0.0.0.0"},{"share":True},{"share":True,"approved_shared_corpus":True,"bind":"0.0.0.0"},{"share":True,"approved_shared_corpus":True,"bind":"10.0.0.2"}):
            with self.assertRaises(ValueError):
                plan(SimpleNamespace(**{**defaults,**override}))
    def test_serial_execution(self):
        entered=threading.Event(); release=threading.Event()
        def slow(q,d,w):
            entered.set(); release.wait(5); return self.fn(q,d,w)
        app=create_app(origin=ORIGIN,docs=self.docs,warnings=[],answer=slow)
        result=[]
        def first():
            with TestClient(app,base_url=ORIGIN) as a:
                result.append(a.post("/api/ask",headers={"Origin":ORIGIN},json={"question":"first"}).status_code)
        t=threading.Thread(target=first); t.start()
        try:
            self.assertTrue(entered.wait(5))
            with TestClient(app,base_url=ORIGIN) as b:
                self.assertEqual(b.get("/api/status").json()["busy"],True)
                self.assertEqual(b.post("/api/ask",headers={"Origin":ORIGIN},json={"question":"second"}).status_code,429)
        finally:
            release.set(); t.join(10)
        self.assertEqual(result,[200])
    def test_error_not_disclosed(self):
        def fail(*_):
            raise RuntimeError("secret path and credential")
        with TestClient(create_app(origin=ORIGIN,docs=self.docs,warnings=[],answer=fail),base_url=ORIGIN) as c:
            r=c.post("/api/ask",headers={"Origin":ORIGIN},json={"question":"x"})
            self.assertEqual(r.status_code,502)
            self.assertNotIn("secret",r.text)
            self.assertFalse(c.get("/api/status").json()["busy"])

if __name__ == "__main__":
    unittest.main()
