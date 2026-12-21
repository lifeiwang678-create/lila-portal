#!/usr/bin/env python3
"""Apply the LILA Report I V03 terminology update to an existing V15/V16 portal."""
import argparse
import difflib
import html
import json
from pathlib import Path
import re
import sys

# English names follow Report I. Japanese and Chinese are explanatory translations.
# Internal IDs, evidence, research branch names, model settings and publications are unchanged.
LANGS = ("en", "ja", "zh")
LABELS = {
    "iTitle": (("I · Imperfect data", "I · 不完全データ", "I · 不完美数据 (Imperfect)"),
               ("I · Imperfection-Aware", "I · Imperfection-Aware（不完全性を考慮）", "I · Imperfection-Aware（不完美性感知）")),
    "laTitle": (("LA · LLM–Agent", "LA · LLM–Agent", "LA · LLM–Agent 智能体辅助"),
                ("LLM–Agent · Assistance", "LLM–Agent · Assistance（支援）", "LLM–Agent · Assistance（智能体辅助）")),
    "prinTitle": (("Core Design Principles:", "設計原則 (Draft 4):", "核心设计原则："),
                  ("Prototype Design Principles:", "プロトタイプ設計原則：", "原型设计原则：")),
    "progHead": (("Team Research & Progress Board (by LILA-X Branch)", "メンバー別 研究・進捗ボード (LILA-X)", "LILA 各分支研究与进展看板"),
                 ("LILA-R · Research & Progress Board", "LILA-R · 研究・進捗ボード", "LILA-R · 研究与进展看板")),
    "iprTitle": (("Three Core Pillars: Infrastructure, Platform & Research (LILA-I / P / R)", "3大構造コンポーネント（並行開発・相互強化）", "三大核心板块：硬件设施 · 共享平台 · 领域研究（LILA-I / P / R）"),
                 ("LILA-I / P / R · Structural Components (Parallel & Mutually Reinforcing)", "LILA-I / P / R · 構造コンポーネント（並行開発・相互強化）", "LILA-I / P / R · 结构组成（并行发展、相互增强）")),
    "rep1T": (("Report I · Vision & Principles", "Report I · ビジョンと原則", "报告 I · 愿景、概念与原则"),
              ("Report I · Vision, Concepts and Principles", "Report I · ビジョン・概念・原則", "报告 I · 愿景、概念与原则")),
    "ag3t": (("3. Paper Scout Agent", "3. 論文収集 Agent", "3. 论文抓取更新 Agent"),
             ("3. Literature Agent · Paper Scout (rule-based)", "3. Literature Agent · 論文収集（ルールベース）", "3. Literature Agent · 文献检索（规则脚本）")),
    "mxImp": (("Imperfect (I)?", "不完全データ対応", "处理不完美数据(I)?"),
              ("Imperfection-Aware (I)?", "Imperfection-Aware（不完全性対応）", "Imperfection-Aware（不完美性感知）")),
}
NEW = {
    "reportTermsTitle": ("LILA: Vision, Concepts and Principles", "LILA：ビジョン・概念・原則", "LILA：愿景、概念与原则"),
    "reportTermsIntro": (
        "An open, evolving Human × AI research ecosystem. LILA-P is its shared platform, not the entire ecosystem. The portal illustrates the ecosystem and its current implementations.",
        "Human × AI による開かれた進化型研究エコシステム。LILA-P はその共有プラットフォームであり、エコシステム全体ではありません。このポータルは構想と現時点の実装を示します。",
        "开放、持续演进的 Human × AI 科研生态系统。LILA-P 是其中的共享平台，而非整个生态系统。本门户展示其理念及当前实现。"),
    "reportTermsElements": ("Four core concepts", "4つの中核概念", "四项核心概念"),
    "reportTermL": ("Longitudinal — change over time, accumulated experience and continuing understanding.",
                    "Longitudinal — 時間的変化、経験の蓄積、継続的理解。", "Longitudinal（纵向）——随时间变化、积累经验与持续理解。"),
    "reportTermI": ("Imperfection-Aware — recognize limitations and uncertainty in data and reasoning.",
                    "Imperfection-Aware — データと推論の不完全性、不確実性を明示する。", "Imperfection-Aware（不完美性感知）——认识数据与推理中的局限和不确定性。"),
    "reportTermLlm": ("LLM–Agent — LLMs, other foundation models and agents participate in research and development.",
                      "LLM–Agent — LLM、他の基盤モデル、エージェントが研究開発に参加する。", "LLM–Agent ——大语言模型、其他基础模型和智能体参与研究与开发。"),
    "reportTermA": ("Assistance — support people and activities according to the goals of each research topic.",
                    "Assistance — 研究テーマの目的に応じて人と活動を支援する。", "Assistance（辅助）——依据具体研究目标支持人的活动。"),
    "reportTermsStructure": ("Three structural components", "3つの構造コンポーネント", "三项结构组成"),
    "reportTermsIPR": (
        "LILA-I · Infrastructure: resources and execution environments. LILA-P · Platform: reusable models, agents, tools, data, knowledge and services. LILA-R · Research: research projects and teams. They develop in parallel and strengthen each other.",
        "LILA-I · Infrastructure：資源と実行環境。LILA-P · Platform：再利用可能なモデル、エージェント、ツール、データ、知識、サービス。LILA-R · Research：研究課題とチーム。並行して発展し、相互に強化する。",
        "LILA-I · Infrastructure（基础设施）：资源和运行环境。LILA-P · Platform（平台）：可复用的模型、智能体、工具、数据、知识和服务。LILA-R · Research（研究）：各研究项目与团队。三者并行发展、相互增强。"),
    "reportTermsThinking": ("Four thinking modes", "4つの思考法", "四种思维方式"),
    "reportTermsModes": ("Computing Thinking · LLM Thinking · Agentic Thinking · Creative Thinking",)*3,
    "reportTermsApproach": ("Research approaches", "研究アプローチ", "研究方式"),
    "reportTermsApproaches": (
        "Full-Cycle AI Participation · Agent-based Research · Problem-driven exploration · Technology-driven exploration",)*3,
    "reportTermsPrinciples": ("Eight fundamental principles", "8つの基本原則", "八项基本原则"),
    "reportTermsScopes": ("Human–agent collaboration scopes", "人とエージェントの協働範囲", "人与智能体的协作范围"),
    "reportTermsScopeList": ("Personal agents · Team agents · Shared agents · Management agents",)*3,
    "reportTermsRoles": ("Researcher roles", "研究者の役割", "研究者角色"),
    "reportTermsRoleList": ("User · Contributor · Co-developer · Co-explorer",)*3,
    "reportTermsStatus": (
        "These terms describe the research vision; not every capability or type of agent is implemented.",
        "これらは研究構想を表す用語であり、すべての機能やエージェントが実装済みという意味ではありません。",
        "以上为研究愿景中的术语，并不表示所有能力和智能体类型均已实现。"),
}
PRINCIPLES = (
    "Human × AI Collaboration", "Full-Cycle AI Participation", "Openness & Inclusiveness",
    "Sharing & Mutual Enhancement", "Freedom to Explore", "Incremental Development",
    "Adaptability & Continuous Evolution", "Responsible Research & AI Use",
)
MARKER = "<!-- LILA_REPORT_I_V03_TERMINOLOGY -->"

def swap(s, old, new, name, count=1):
    if old == new:
        return s
    n, m = s.count(old), s.count(new)
    if n == count and m == 0:
        return s.replace(old, new)
    if n == 0 and m == count:
        return s
    raise ValueError(f"{name}: expected {count} old or new anchor(s); got old={n}, new={m}. No files written.")

def change_dict(s, key, before, after):
    pat = re.compile(r'(\b'+re.escape(key)+r'\s*:\s*)("(?:\\.|[^"\\])*")')
    found = list(pat.finditer(s))
    if len(found) != 3:
        raise ValueError(f"translation key {key}: expected 3 entries, got {len(found)}")
    actual = tuple(json.loads(m.group(2)) for m in found)
    if actual == after:
        return s
    if actual != before:
        raise ValueError(f"translation key {key} changed upstream; no files written")
    for m, replacement in reversed(list(zip(found, after))):
        s = s[:m.start(2)] + json.dumps(replacement, ensure_ascii=False) + s[m.end(2):]
    return s

def change_dom(s, attr, identifier, old, new):
    pat = re.compile(r'('+re.escape(attr)+'="'+re.escape(identifier)+r'"[^>]*>)([^<]*)(</)')
    matches = list(pat.finditer(s))
    if len(matches) != 1:
        raise ValueError(f"{identifier}: expected exactly one HTML label")
    m = matches[0]
    actual = html.unescape(m.group(2))
    if actual == new:
        return s
    if actual != old:
        raise ValueError(f"{identifier}: HTML label changed upstream")
    return s[:m.start(2)] + html.escape(new, quote=False) + s[m.end(2):]

def overview_block():
    def tag(t, key, cls):
        return f'<{t} class="{cls}" data-i18n="{key}">{html.escape(NEW[key][0])}</{t}>'
    heading = "font-extrabold text-xs text-slate-900"
    body = "text-xs text-slate-600 leading-relaxed"
    rows = [
        tag("p", "reportTermsIntro", body),
        tag("h3", "reportTermsElements", heading),
        '<ul class="list-disc pl-5 space-y-1">' + "".join(tag("li", k, body) for k in ("reportTermL","reportTermI","reportTermLlm","reportTermA")) + "</ul>",
    ]
    for a,b in (("reportTermsStructure","reportTermsIPR"),("reportTermsThinking","reportTermsModes"),
                ("reportTermsApproach","reportTermsApproaches")):
        rows.extend([tag("h3",a,heading),tag("p",b,body)])
    rows += [tag("h3","reportTermsPrinciples",heading), '<ul class="grid grid-cols-1 sm:grid-cols-2 list-disc pl-5 gap-1 text-xs text-slate-600">' + "".join(f"<li>{html.escape(p)}</li>" for p in PRINCIPLES) + "</ul>"]
    for a,b in (("reportTermsScopes","reportTermsScopeList"),("reportTermsRoles","reportTermsRoleList")):
        rows.extend([tag("h3",a,heading),tag("p",b,body)])
    rows.append(tag("p","reportTermsStatus","text-xs italic text-slate-500"))
    return ("      "+MARKER+"\n"
            '      <details class="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">\n'
            '        '+tag("summary","reportTermsTitle","cursor-pointer text-sm font-extrabold text-slate-900")+'\n'
            '        <div class="space-y-2 mt-3">\n          '+"\n          ".join(rows)+'\n        </div>\n      </details>\n\n')

def update_html(s):
    # Only the dictionary and plain-text labels are patched; no feed/project arrays or IDs.
    for key, (old, new) in LABELS.items():
        s = change_dict(s, key, old, new)
        if f'data-i18n="{key}"' in s and key != "iprTitle" and key != "rep1T":
            s = change_dom(s, "data-i18n", key, old[0], new[0])
    # Existing structural heading and flow retain their design, but match the formal wording.
    s = change_dom(s, "data-i18n","iprTitle","Structural Components (Parallel R&D · Mutual Enhancement)", LABELS["iprTitle"][1][0])
    # L/ I / LA remain internal interaction selectors, not the four formal concepts.
    for old,new in (
        ("<strong>I · Imperfect Data:</strong> Measure how reliable data is, carry uncertainty forward, and limit actions accordingly.",
         "<strong>I · Imperfection-Aware:</strong> Recognize limitations in data and reasoning; carry uncertainty forward and limit actions accordingly."),
        ("<strong>I · 不完全データ:</strong> データの信頼度を測り、不確実性を保持したまま結論や行動を制限します。",
         "<strong>I · Imperfection-Aware:</strong> データと推論の不完全性を考慮し、不確実性を保持したまま結論や行動を制限します。"),
        ("<strong>I · 不完美数据（Imperfect Data）：</strong>显式刻画缺失、噪声与冲突，传递置信度（CI）并限制盲目推断。",
         "<strong>I · Imperfection-Aware（不完美性感知）：</strong>识别数据与推理的局限，传递置信度（CI）并约束推断。"),
        ("<strong>LA · LLM–Agent:</strong> Agents reason with tools, respect confidence gates, and use language to clarify.",
         "<strong>LLM–Agent · Assistance:</strong> In this prototype, agents reason with tools, respect confidence gates, and use language to clarify."),
        ("<strong>LA · LLM–Agent:</strong> ツールで推論し、信頼度ゲートに従って行動・対話します。",
         "<strong>LLM–Agent · Assistance:</strong> このプロトタイプではツールで推論し、信頼度ゲートに従って行動・対話します。"),
        ("<strong>LA · LLM–Agent 智能体辅助：</strong>在置信度门控与策略约束下调用工具并自然交互。",
         "<strong>LLM–Agent · Assistance（智能体辅助）：</strong>本原型在置信度门控与策略约束下调用工具并自然交互。"),
    ):
        s = swap(s, old, new, "pillar explanation")
    # Model-directed agent titles; the rule-based literature card above is separate.
    for key, old, new in (
        ("paperTitle", ("Paper Scout · Model-directed search","文献 Agent · 模型自主检索","論文エージェント · モデル主導の検索"),
         ("Literature Agent · Paper Scout (local LLM)","Literature Agent · 文献检索（本地 LLM）","Literature Agent · 論文検索（ローカル LLM）")),
        ("knowledgeTitle", ("Knowledge Agent · Local documents","知识 Agent · 本地文档","知識エージェント · ローカル文書"),
         ("Knowledge Agent · Private document retrieval","Knowledge Agent · 私有文档检索","Knowledge Agent · 非公開文書検索")),
    ):
        s = change_dict(s,key,old,new)
        dom = "local-agent-paper-title" if key == "paperTitle" else "local-agent-knowledge-title"
        s = change_dom(s,"id",dom,old[0],new[0])
    # Key additions for trilingual UI; keep existing translations intact.
    anchor = "    const PILLAR_DETAILS = {"
    addition = "    // LILA_REPORT_I_V03_TERMINOLOGY: added translations\n"
    for i, lang in enumerate(LANGS):
        addition += f"    Object.assign(I18N.{lang}, "+json.dumps({k:v[i] for k,v in NEW.items()}, ensure_ascii=False)+");\n"
    if addition not in s:
        if "LILA_REPORT_I_V03_TERMINOLOGY: added translations" in s or s.count(anchor)!=1:
            raise ValueError("terminology translation anchor changed")
        s = s.replace(anchor, addition+"\n"+anchor,1)
    if MARKER not in s:
        anchor2 = "            <!-- Visual Panorama SVG -->"
        if s.count(anchor2)!=1:
            raise ValueError("overview insertion anchor changed")
        s = s.replace(anchor2, overview_block()+anchor2,1)
    elif overview_block() not in s:
        raise ValueError("existing Report I terminology block was edited; review manually")
    return s

def update_readme(s):
    s = swap(s, "**LILA — Longitudinal · Imperfect data · LLM–Agent enabler**",
             "**LILA — Longitudinal · Imperfection-Aware · LLM–Agent · Assistance**", "README expansion")
    s = swap(s, "Interactive research portal and zero-API-key automation hub for the Hosei University Ma Lab LILA initiative.",
             "Interactive research portal for the LILA research ecosystem. LILA-I (Infrastructure), LILA-P (Platform), and LILA-R (Research) are complementary structural components; this portal is not the entire ecosystem.", "README scope")
    return s

def update_setup(s):
    s = swap(s,"## 3. LILA Knowledge Agent（局域网/本机私有问答）",
             "## 3. Knowledge Agent（局域网/本机私有文档问答）","setup knowledge title")
    s = swap(s,"## 4. Local Paper Scout Agent","## 4. Literature Agent · Paper Scout（本地 LLM）","setup paper title")
    return s

def update_agent(s):
    s = swap(s,"LLM/agent-assisted human-state research across relevant LILA branches.",
             "LLM/agent-assisted human-state research across relevant LILA-R (Research) branches.","agent terminology")
    return s

TRANSFORMS = {"index.html": update_html, "README.md": update_readme,
              "LOCAL_AGENT_SETUP_ZH.md": update_setup, "scripts/lila_local_agent.py": update_agent}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Write verified changes; default is dry-run")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Portal repository root")
    args = parser.parse_args()
    plans = []
    try:
        for path, transform in TRANSFORMS.items():
            target = args.root / path
            raw = target.read_bytes()
            # Preserve Windows CRLF and any UTF-8 BOM.
            bom = raw.startswith(b"\xef\xbb\xbf")
            old = raw.decode("utf-8-sig")
            crlf = "\r\n" in old
            text = old.replace("\r\n","\n")
            new = transform(text)
            if new != text:
                result = new.replace("\n","\r\n") if crlf else new
                plans.append((target, raw, (b"\xef\xbb\xbf" if bom else b"")+result.encode("utf-8"), text,new,path))
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 1
    # Validate every target before writing any of them.
    for target, raw, *_ in plans:
        if target.read_bytes()!=raw:
            print(f"STOP: {target} changed after read; no files written",file=sys.stderr)
            return 1
    for target, raw, encoded, old, new, path in plans:
        count = sum(line.startswith(("+","-")) and not line.startswith(("+++","---")) for line in difflib.unified_diff(old.splitlines(),new.splitlines()))
        print(f"{'UPDATE' if args.apply else 'WOULD UPDATE'} {path} ({count} changed lines)")
        if args.apply:
            target.write_bytes(encoded)
    print(f"{len(plans)} file(s) {'updated' if args.apply else 'would change'}.")
    print("No project/feed/paper data, private config, IDs, model settings or assets were edited.")
    if not args.apply:
        print("Run again with --apply after checking the planned paths.")
    else:
        print("Review git diff before committing.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
