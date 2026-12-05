import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ALL_BRANCHES = ["LILA-S", "LILA-H", "LILA-E", "LILA-A", "LILA-C", "LILA-B", "LILA-R"]
REQUIRED_IMAGES = [
    "LILA：不完美数据下的纵向智能.png",
    "LILA三角互联关系图-1.png",
    "LILA：观察、适应与系统改进-4.png",
    "LILA核心平台：架构与研究支持-3.png",
    "LILA研究领域：互联与共享方法-2.png",
]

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

    pubs = json.loads(Path("data/publications.json").read_text(encoding="utf-8")) if Path("data/publications.json").exists() else []
    urls = [item["url"] for item in (feed + pubs) if item.get("url")]
    broken = []
    for u in urls:
        ok, code = check_url(u)
        if not ok:
            broken.append({"url": u, "status": code})

    missing_images = [img for img in REQUIRED_IMAGES if not Path(img).exists()]
    active = sorted({p.get("branch") for p in projects if p.get("branch") in ALL_BRANCHES})
    missing = [b for b in ALL_BRANCHES if b not in active]

    status = {
        "last_checked": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_links": len(urls),
        "broken_links": broken,
        "missing_images": missing_images,
        "active_branches": active,
        "missing_branches": missing,
    }
    Path("data/ops_status.json").write_text(
        json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Checked {len(urls)} links ({len(broken)} broken), {len(missing_images)} missing imgs, {len(active)}/{len(ALL_BRANCHES)} branches active.")

if __name__ == "__main__":
    main()
