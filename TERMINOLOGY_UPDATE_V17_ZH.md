# LILA Portal V17 · Report I V03 术语更新

适用范围：已安装 V15 和 V16 的现有 Git 仓库。本 ZIP 不含旧版本网页或数据文件，不会用旧快照覆盖协作者的新内容。

## 正式术语

- LILA — Longitudinal · Imperfection-Aware · LLM–Agent · Assistance。四项概念分别定义，现有三张交互卡片仍作为原型示例；原型内部的 L/I/LA 选择器保持不变。
- LILA Research Ecosystem 是整体；LILA-I · Infrastructure、LILA-P · Platform、LILA-R · Research 是并行发展、相互增强的结构组成。
- Computing Thinking、LLM Thinking、Agentic Thinking、Creative Thinking。
- Full-Cycle AI Participation、Agent-based Research、Problem-driven exploration、Technology-driven exploration。
- 八项基本原则：Human × AI Collaboration；Full-Cycle AI Participation；Openness & Inclusiveness；Sharing & Mutual Enhancement；Freedom to Explore；Incremental Development；Adaptability & Continuous Evolution；Responsible Research & AI Use。
- Personal agents、Team agents、Shared agents、Management agents；User、Contributor、Co-developer、Co-explorer。均为研究概念，并非宣称已经实现。
- Literature Agent · Paper Scout：区分规则脚本和已接入本地模型的模型驱动检索。Knowledge Agent 标明私有文档检索，不改变权限、工具调用或发布机制。
- EN/日本語/中文使用统一正式英文名称及必要解释。报告中的正式英文名称优先，日文与中文解释为本次翻译。

## Windows PowerShell 安装

进入当前仓库，确认没有未提交的工作。若 git pull 冲突，停止并先处理冲突。请使用本次下载的 V17 ZIP，不要选 V16。

    git status
    git pull origin main --no-rebase
    $latestZip = Get-ChildItem "$HOME\Downloads\lila-portal-automation*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    Write-Host "Using:" $latestZip.Name
    Expand-Archive -Path $latestZip.FullName -DestinationPath . -Force
    python scripts/update_lila_terminology.py
    python scripts/update_lila_terminology.py --apply
    git diff --stat
    git diff
    python -m unittest discover -s tests -v

若脚本输出 STOP，表示目标版本的术语锚点不符或已有同一处的编辑；无需自行覆盖 index.html。请保留当前代码并检查差异，所有目标文件在写入之前完成匹配验证。

经核对后：

    git add index.html README.md LOCAL_AGENT_SETUP_ZH.md scripts/lila_local_agent.py scripts/update_lila_terminology.py TERMINOLOGY_UPDATE_V17_ZH.md
    git commit -m "Align LILA portal terminology with Report I V03"
    git push origin main

可选：已安装 Node.js 时，执行 node tests/test_portal_panel.js。
脚本重复运行不会重复添加术语模块。

## 保护范围与限制

不修改 data/、私有模型配置、Agent 命令或 JSON 动作模式、GitHub Actions、图片和视频。Report I 没有指定领域分支新 ID，因此 LILA-S/H/E/A/C/B/Rob 等现有分支 ID 不重命名。历史文献标签、既有图片内容和视频字幕不做全局替换。新术语模块位于 Overview，原有工程设计原则标注为原型设计原则。

本次离线在 V15+V16 基础上验证，另外模拟了新成员项目与 index.html 中不相关的新增内容；未连接实验室 GPU，未验证当前 GitHub 分支、真实浏览器完整布局及 NAS 问答。
