"""Offline tests: one model call, valid citations, timeout, evidence preview."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from knowledge_fast import fast_knowledge, retrieve_evidence
from local_llm import AgentError
try:
    from fastapi.testclient import TestClient
    from lila_web_server import create_app
except ImportError:
    TestClient = None

DOCS = [
    {"id":"D1","source":"Report I.docx","locator":"paragraphs, chunk 3","text":"Longitudinal Imperfection-Aware LLM-Agent Assistance are four core concepts of LILA."},
    {"id":"D2","source":"Report I.docx","locator":"paragraphs, chunk 5","text":"LILA-I Infrastructure, LILA-P Platform and LILA-R Research are structural components, developed in parallel with mutual feedback."},
    {"id":"D3","source":"Report I.docx","locator":"paragraphs, chunk 6","text":"Eight fundamental principles include Sharing & Mutual Enhancement, Openness & Inclusiveness, and Responsible Research."},
    {"id":"D4","source":"other.txt","locator":"text, chunk 1","text":"Sleep staging and radar signal processing are example research topics."},
]
class Model:
    last_response={}
    def __init__(self, answer="[D2] The three structural components develop in parallel.", error=None):
        self.output=answer; self.error=error; self.calls=0
    def ask(self,system,payload):
        self.calls+=1
        assert len(payload["evidence"])<=6
        assert sum(len(d["text"]) for d in payload["evidence"])<=7800
        if self.error: raise self.error
        return self.output

Q = "How do LILA-I, LILA-P and LILA-R interact?"
class FastTests(unittest.TestCase):
    def test_topic_rank(self):
        selected,_=retrieve_evidence(DOCS,Q)
        self.assertEqual(selected[0]["id"],"D2")
        selected,_=retrieve_evidence(DOCS,"请解释 LILA 的八项基本研究原则。")
        self.assertEqual(selected[0]["id"],"D3")
    def test_one_model_call(self):
        model=Model()
        out=fast_knowledge(model,Q,DOCS,[])
        self.assertEqual(model.calls,1)
        self.assertEqual(out["status"],"answered")
        self.assertEqual([d["id"] for d in out["sources"]],["D2"])
    def test_timeout(self):
        model=Model(error=TimeoutError("internal private detail"))
        out=fast_knowledge(model,Q,DOCS,[])
        self.assertEqual(out["status"],"evidence_only")
        self.assertEqual(out["diagnostic"],"model_timeout")
        self.assertEqual(out["answer"],"")
        self.assertTrue(out["sources"])
        self.assertNotIn("internal private detail",str(out))
        self.assertEqual(model.calls,1)
    def test_wrapped_timeout(self):
        exc=AgentError("Local model request failed (TimeoutError)")
        out=fast_knowledge(Model(error=exc),Q,DOCS,[])
        self.assertEqual(out["diagnostic"],"model_timeout")
    def test_no_evidence(self):
        m=Model()
        out=fast_knowledge(m,"zzyxw",DOCS,[])
        self.assertEqual(out["status"],"no_evidence")
        self.assertEqual(m.calls,0)
    def test_reject_unknown_and_missing_cites(self):
        for answer in ("Made up [D999]","No cites","<think>unsupported"):
            out=fast_knowledge(Model(answer),Q,DOCS,[])
            self.assertEqual(out["status"],"evidence_only")
            self.assertEqual(out["answer"],"")
    def test_truncated(self):
        model=Model()
        model.last_response={"finish_reason":"length"}
        self.assertEqual(fast_knowledge(model,Q,DOCS,[])["diagnostic"],"incomplete_output")
    @unittest.skipIf(TestClient is None,"FastAPI/httpx unavailable")
    def test_preview_and_evidence_only_api(self):
        origin="http://127.0.0.1:8765"
        m=Model(error=TimeoutError())
        app=create_app(origin=origin,docs=DOCS,warnings=[],answer=lambda q,d,w:fast_knowledge(m,q,d,w),strategy="fast")
        with TestClient(app,base_url=origin) as c:
            h={"Origin":origin}
            r=c.post("/api/evidence",headers=h,json={"question":Q})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["sources"][0]["id"],"D2")
            self.assertEqual(m.calls,0)
            self.assertEqual(c.post("/api/evidence",headers=h,json={"question":Q,"root":"/"}).status_code,400)
            self.assertEqual(c.post("/api/evidence",headers={"Origin":"https://evil.example"},json={"question":Q}).status_code,403)
            r=c.post("/api/ask",headers=h,json={"question":Q})
            self.assertEqual(r.status_code,200)
            self.assertEqual(r.json()["status"],"evidence_only")
            self.assertEqual(r.json()["diagnostic"],"model_timeout")
            self.assertTrue(r.json()["sources"])
            self.assertEqual(m.calls,1)
    @unittest.skipIf(TestClient is None,"FastAPI/httpx unavailable")
    def test_shared_preview_requires_auth(self):
        origin="https://lab.example:8765"
        app=create_app(origin=origin,docs=DOCS,warnings=[],answer=lambda *_:{},strategy="fast",
                       shared=True,password="sample-example-password")
        with TestClient(app,base_url=origin) as c:
            self.assertEqual(c.post("/api/evidence",headers={"Origin":origin},json={"question":Q}).status_code,401)

if __name__=="__main__":
    unittest.main()
