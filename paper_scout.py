import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

QUERY = (
    '(ti:wearable OR abs:wearable OR ti:longitudinal OR abs:"LLM agent" OR ti:EEG) '
    'AND (abs:health OR abs:sleep OR abs:affect OR abs:personal OR abs:missing)'
)
MAX_RESULTS = 8

def infer_tag(text: str) -> str:
    t = text.lower()
    if "sleep" in t:
        return "LILA-S"
    if "affect" in t or "emotion" in t or "stress" in t or "mood" in t:
        return "LILA-A"
    if "eeg" in t or "cognit" in t:
        return "LILA-C"
    if "health" in t:
        return "LILA-H"
    return "Core"

def fetch_arxiv(query: str, max_results: int = 8):
    params = urllib.parse.urlencode({
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    })
    url = f"https://export.arxiv.org/api/query?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "LILA-Paper-Scout/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()

    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(xml_bytes)
    entries = []
    for entry in root.findall("a:entry", ns):
        raw_id = (entry.findtext("a:id", "", ns) or "").strip()
        arxiv_id = raw_id.rsplit("/", 1)[-1].split("v")[0]
        abs_url = f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else raw_id
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", "", ns) or "")).strip()
        summary = re.sub(r"\s+", " ", (entry.findtext("a:summary", "", ns) or "")).strip()
        published = (entry.findtext("a:published", "", ns) or "")[:10]
        short_note = summary[:197].rstrip() + "..." if len(summary) > 200 else summary
        entries.append({
            "id": f"arxiv-{arxiv_id or published}",
            "type": "Paper",
            "tag": infer_tag(f"{title} {summary}"),
            "date": published,
            "by": "arXiv Auto-Scout",
            "title": title,
            "url": abs_url,
            "note": short_note,
            "locked": True,
        })
    return entries

def main():
    feed_path = Path("data/feed.json")
    existing = json.loads(feed_path.read_text(encoding="utf-8"))
    seen_urls = {x.get("url", "").rstrip("/") for x in existing}
    seen_titles = {x.get("title", "").strip().lower() for x in existing}

    new_items = []
    for item in fetch_arxiv(QUERY, MAX_RESULTS):
        if item["url"].rstrip("/") in seen_urls or item["title"].lower() in seen_titles:
            continue
        new_items.append(item)

    if new_items:
        updated = new_items + existing
        feed_path.write_text(
            json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Added {len(new_items)} new papers from arXiv.")

if __name__ == "__main__":
    main()
