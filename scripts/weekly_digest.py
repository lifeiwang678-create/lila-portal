import json
import os
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ALL_BRANCHES = ["LILA-S", "LILA-H", "LILA-E", "LILA-A", "LILA-C", "LILA-B", "LILA-Rob"]

def parse_issue_body(body: str) -> dict:
    fields = {}
    current = None
    buf = []
    for line in (body or "").splitlines():
        m = re.match(r"^###\s+(.+)$", line.strip())
        if m:
            if current:
                fields[current] = "\n".join(buf).strip()
            current = m.group(1).strip()
            buf = []
        else:
            buf.append(line)
    if current:
        fields[current] = "\n".join(buf).strip()
    return fields

def fetch_weekly_issues(repo: str, token: str):
    if not repo or not token:
        return []
    url = f"https://api.github.com/repos/{repo}/issues?labels=weekly-update&state=open&per_page=50"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "LILA-Weekly-Digest/1.1",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

def main():
    proj_path = Path("data/projects.json")
    projects = json.loads(proj_path.read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in projects}

    repo = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    issues = fetch_weekly_issues(repo, token)

    for iss in issues:
        fields = parse_issue_body(iss.get("body", ""))
        branch = fields.get("Branch", "LILA-S").split()[0]
        if branch == "LILA-R":
            branch = "LILA-Rob"
        if branch not in ALL_BRANCHES:
            branch = "LILA-S"
        pid = f"issue-{iss['number']}"
        by_id[pid] = {
            "id": pid,
            "branch": branch,
            "author": iss.get("user", {}).get("login", "member"),
            "status": fields.get("Status", "In Progress"),
            "title": fields.get("Project / Task Title", iss.get("title", "Weekly Update")),
            "summary": fields.get("Weekly Progress", ""),
            "blocker": "" if fields.get("Blockers", "_No response_") == "_No response_" else fields.get("Blockers", ""),
            "next": "" if fields.get("Next Step", "_No response_") == "_No response_" else fields.get("Next Step", ""),
            "updatedAt": (iss.get("updated_at") or "")[:10],
            "locked": False,
        }

    merged = list(by_id.values())
    proj_path.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    missing = [b for b in ALL_BRANCHES if not any(p.get("branch") == b for p in merged)]
    lines = [f"# LILA Weekly Digest ({now_str})", ""]
    if missing:
        lines.append(f"> ⚠️ Pending Branches ({len(missing)}/7): {', '.join(missing)}")
        lines.append("")

    wechat = [f"【LILA 实验室周报 {now_str}】"]
    for b in ALL_BRANCHES:
        items = [p for p in merged if p.get("branch") == b]
        lines.append(f"## {b} ({len(items)})")
        if not items:
            lines.append("- _Pending update_")
            wechat.append(f"• {b}: 待认领/更新")
        else:
            for it in items:
                lines.append(f"- **{it['title']}** ({it['status']} · {it['author']}): {it['summary']}")
                if it.get("blocker"):
                    lines.append(f"  - Blocker: {it['blocker']}")
                if it.get("next"):
                    lines.append(f"  - Next: {it['next']}")
                wechat.append(f"• {b} | {it['title']} ({it['author']}): {it['summary'][:45]}")
        lines.append("")

    lines.append("## WeChat Summary")
    lines.append("```text")
    lines.extend(wechat)
    lines.append("```")

    Path("reports").mkdir(exist_ok=True)
    Path("reports/weekly-latest.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Digest generated with {len(merged)} project entries ({len(missing)} branches pending).")

if __name__ == "__main__":
    main()
