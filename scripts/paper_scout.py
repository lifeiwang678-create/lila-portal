import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

QUERIES = [
    '(ti:wearable OR abs:wearable OR ti:longitudinal) AND (abs:"LLM" OR abs:"language model" OR abs:agent)',
    '(ti:EEG OR ti:sleep OR abs:"missing data" OR abs:affective) AND (abs:longitudinal OR abs:uncertainty OR abs:personal)',
]
MAX_PER_QUERY = 10
MAX_NEW_PER_RUN = 5

KEYWORDS_WEIGHT = {
    "wearable": 3, "longitudinal": 3, "imperfect": 3, "missing": 2,
    "uncertainty": 2, "agent": 2, "llm": 2, "sleep": 2,
    "eeg": 2, "affect": 2, "emotion": 2, "personal": 1, "health": 1,
}

def infer_tag(text: str) -> str:
    t = text.lower()
    if "sleep" in t:
        return "LILA-S"
    if "eeg" in t or "brain" in t or "neural" in t:
        return "LILA-B"
    if "affect" in t or "emotion" in t or "mood" in t or "stress" in t:
        return "LILA-E"
    if "cognit" in t or "working memory" in t:
        return "LILA-C"
    if "activity" in t or "behavior" in t or "gait" in t:
        return "LILA-A"
    if "health" in t or "clinical" in t:
        return "LILA-H"
    return "Core"

def score_text(text: str) -> int:
    t = text.lower()
    return sum(w for k, w in KEYWORDS_WEIGHT.items() if k in t)

def fetch_arxiv(query: str, max_results: int = 10, include_abstract: bool = False):
    params = urllib.parse.urlencode({
        "search_query": query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    })
    url = f"https://export.arxiv.org/api/query?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "LILA-Paper-Scout/1.1"})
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
        authors = [a.findtext("a:name", "", ns).strip() for a in entry.findall("a:author", ns) if a.findtext("a:name", "", ns)]
        first_author = authors[0] if authors else "Unknown"
        author_str = f"{first_author} et al." if len(authors) > 1 else first_author
        short_note = summary[:197].rstrip() + "..." if len(summary) > 200 else summary
        entries.append({
            "id": f"arxiv-{arxiv_id or published}",
            "type": "Paper",
            "tag": infer_tag(f"{title} {summary}"),
            "date": published,
            "by": f"arXiv · {author_str}",
            "authors": "; ".join(authors[:5]),
            "arxivId": arxiv_id,
            "title": title,
            "url": abs_url,
            "note": short_note,
            "score": score_text(f"{title} {summary}"),
            "locked": True,
        })
        if include_abstract:
            entries[-1]["abstract"] = summary
    return entries

def main():
    feed_path = Path("data/feed.json")
    existing = json.loads(feed_path.read_text(encoding="utf-8"))
    seen_urls = {(x.get("url") or "").rstrip("/") for x in existing}
    seen_titles = set()
    for x in existing:
        raw_t = x.get("title", "")
        if isinstance(raw_t, dict):
            for v in raw_t.values():
                if isinstance(v, str) and v.strip():
                    seen_titles.add(v.strip().lower())
        elif isinstance(raw_t, str) and raw_t.strip():
            seen_titles.add(raw_t.strip().lower())

    candidates = []
    for q in QUERIES:
        try:
            candidates.extend(fetch_arxiv(q, MAX_PER_QUERY))
        except Exception as e:
            print(f"Query warning: {e}")

    deduped = []
    for item in sorted(candidates, key=lambda x: (x["score"], x["date"]), reverse=True):
        u = item["url"].rstrip("/")
        t = item["title"].lower()
        if u in seen_urls or t in seen_titles or item["score"] < 3:
            continue
        seen_urls.add(u)
        seen_titles.add(t)
        item.pop("score", None)
        deduped.append(item)
        if len(deduped) >= MAX_NEW_PER_RUN:
            break

    if deduped:
        updated = deduped + existing
        feed_path.write_text(
            json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(f"Added {len(deduped)} high-relevance papers from arXiv.")

if __name__ == "__main__":
    main()
