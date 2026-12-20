"""Local, read-only document retrieval with traceable evidence IDs."""
from __future__ import annotations
import math
import re
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from local_llm import AgentError

def read_document(path):
    suffix = path.suffix.lower()
    if suffix in (".txt", ".md"):
        return [("text", path.read_text(encoding="utf-8-sig", errors="replace"))]
    if suffix == ".docx":
        with zipfile.ZipFile(path) as z:
            root = ET.fromstring(z.read("word/document.xml"))
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        paras = ["".join(t.text or "" for t in p.findall(".//w:t", ns)) for p in root.findall(".//w:p", ns)]
        return [("paragraphs", "\n".join(p for p in paras if p.strip()))]
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise AgentError("PDF support needs: python -m pip install pypdf") from exc
        reader = PdfReader(str(path))
        return [(f"p.{i+1}", p.extract_text() or "") for i, p in enumerate(reader.pages)]
    return []

def tokenize(text):
    return re.findall(r"[a-z0-9][a-z0-9_\-]*|[\u3400-\u9fff\u3040-\u30ff]", text.casefold())

def build_corpus(roots, include_confidential=False):
    chunks, warnings, seen = [], [], set()
    for directory in roots:
        root = Path(directory).expanduser().resolve()
        if not root.is_dir():
            raise AgentError(f"Directory does not exist: {root}")
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in (".pdf", ".docx", ".txt", ".md"):
                continue
            real = path.resolve()
            if root not in real.parents or real in seen or path.is_symlink() or path.name.startswith("~$"):
                continue
            labels = [p.casefold() for p in real.parts]
            if any("archive" in p for p in labels):
                continue
            if not include_confidential and any("confidential" in p or "hilab" in p for p in labels):
                continue
            seen.add(real)
            if len(seen) > 200:
                raise AgentError("More than 200 documents; select narrower roots.")
            try:
                sections = read_document(real)
            except Exception as exc:
                warnings.append(f"{path.name}: {str(exc)[:150]}")
                continue
            has_text = False
            for locator, content in sections:
                content = re.sub(r"\s+", " ", content).strip()
                if not content:
                    continue
                has_text = True
                for start in range(0, len(content), 1050):
                    excerpt = content[start:start+1250]
                    if len(excerpt) < 25:
                        continue
                    chunks.append({"id": f"D{len(chunks)+1}", "source": str(path.relative_to(root)),
                                   "locator": f"{locator}, chunk {start//1050+1}", "text": excerpt})
            if not has_text:
                warnings.append(f"{path.name}: no extractable text (OCR may be needed).")
    if not chunks:
        raise AgentError("No extractable approved document text. " + "; ".join(warnings[:3]))
    return chunks, warnings

def retrieve(chunks, query, limit=4):
    words = set(tokenize(query)) or {"lila"}
    ranked = []
    for chunk in chunks:
        freq = Counter(tokenize(chunk["source"] + " " + chunk["text"]))
        score = sum(1 + math.log(freq[w]) for w in words if freq[w])
        ranked.append((score, chunk))
    ranked.sort(key=lambda x: -x[0])
    found, sources = [], set()
    for score, doc in ranked:
        if score <= 0 or doc["source"] in sources:
            continue
        found.append(doc); sources.add(doc["source"])
        if len(found) >= limit:
            return found
    seen = {x["id"] for x in found}
    for score, doc in ranked:
        if score > 0 and doc["id"] not in seen:
            found.append(doc)
        if len(found) >= limit:
            break
    return found
