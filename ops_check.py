import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ALL_BRANCHES = ["LILA-S", "LILA-H", "LILA-A", "LILA-B", "LILA-C", "LILA-W"]

def check_url(url: str, timeout: int = 10) -> tuple[bool, int]:
    headers = {"User-Agent": "LILA-Portal-OpsCheck/1.0"}
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return (resp.status < 400, resp.status)
        except urllib.error.HTTPError as e:
            if e.code in (403, 405) and method == "HEAD":
                continue
            if e.code in (403, 429):
                # Site reachable but rate-limited/bot-protected
                return (True, e.code)
            return (False, e.code)
        except Exception:
            if method == "HEAD":
                continue
            return (False, 0)
    return (False, 0)

def main():
    feed = json.loads(Path("data/feed.json").read_text(encoding="utf-8"))
    projects = json.loads(Path("data/projects.json").read_text(encoding="utf-8"))

    urls = [item["url"] for item in feed if item.get("url")]
    broken = []
    for u in urls:
        ok, code = check_url(u)
        if not ok:
            broken.append({"url": u, "status": code})

    active = sorted({p.get("branch") for p in projects if p.get("branch") in ALL_BRANCHES})
    missing = [b for b in ALL_BRANCHES if b not in active]

    status = {
        "last_checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_links": len(urls),
        "broken_links": broken,
        "active_branches": active,
        "missing_branches": missing,
    }
    Path("data/ops_status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Checked {len(urls)} links ({len(broken)} broken), {len(active)}/6 branches active.")

if __name__ == "__main__":
    main()
