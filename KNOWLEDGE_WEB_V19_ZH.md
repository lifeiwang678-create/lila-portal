# Knowledge Agent V19 · 快速问答与证据预览

适用：已经安装 V18。此增量只替换 V18 的网页服务脚本和前端 JS，新增快速检索模块、测试及本说明。不替换公开 Portal、Agent CLI、模型配置、数据文件、成员研究进展或其他协作者内容。

## 改动

V18 在每次问题中先让模型决定检索，再将得到的证据送入后续推理。已观察到多轮请求超时，网页未返回结果。V19 默认 Fast QA：本地关键词检索和 LILA 专有词扩展，先展示候选文档证据，再只进行一次带原文证据的 LLM 问答；每次最多送入六个片段，控制上下文，不要求模型输出复杂 JSON 动作。回答必须包含真实检索 ID，缺失/未知引用、截断回答、推理超时或返回异常时不会冒充成功，页面明确展示错误分类及检索证据。证据预览不是最终答案或已验证引用。

关键词匹配仍非完整语义检索，模型回答和引用的语义相关性需人工核查；保留旧 --mode agent 多轮自主检索，默认快速模式是常规 RAG，不是多轮自主规划 Agent。两种模式都不向 GitHub 发布内容，共享模式的原有权限保护不改变。证据预览和最终请求会重复执行本地（CPU）检索，只有最终请求产生模型调用。

## 安装和运行

按 Ctrl+C 停止现有 V18 服务器。在当前仓库执行：

    cd "$HOME\lila-portal"
    $latestZip = Get-ChildItem "$HOME\Downloads\lila-portal-automation*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    Write-Host "Using:" $latestZip.Name

确认选中 V19，然后：

    Expand-Archive -Path $latestZip.FullName -DestinationPath . -Force
    python scripts/lila_web_server.py --root "Z:\LILA-Docs-2026-12"

不需要重装依赖或修改私有模型配置。已配置的 timeout_seconds=600 仍然有效。看到 V19 · Knowledge mode: fast 后，在同一台电脑浏览器打开 http://127.0.0.1:8765/ ，按 Ctrl+F5 刷新。

测试：

    How do LILA-I, LILA-P and LILA-R interact within the LILA research ecosystem? Please cite the relevant documents.

页面先展示检索候选，后等待单次模型回答。若仍然超时，应检查 LM Studio 是否被其他实验占用，以及服务器任务队列、模型日志（不要公开内部文档或推理内容）。此时可以读取页面候选证据，但不能视为模型回答完成。原版多轮模式仍可用：

    python scripts/lila_web_server.py --root "Z:\LILA-Docs-2026-12" --mode agent

切换模式前应 Ctrl+C 停止当前网页服务。实际实验室模型性能、完整 NAS 语料检索质量需重新验证。当前默认 Fast QA 不自动规划第二次检索，不保证任意复杂问题都能从有限证据完成回答。

## 本地测试

    python -m unittest discover -s tests -v

已对 V15+V16+V18 基础代码执行 29 项离线测试（含 9 项新增测试），覆盖单次模型问答、超时、证据预览、引用验证、无证据、认证、同源请求与原 Agent 功能。模拟模型测试不等同于真实 Qwen 推理测试。对用户提供的 Report I 测试了关键词检索，但没有连接实验室 NAS。

完成实际问答验证后，如需提交代码，请仅暂存 V19 修改：

    git status
    git add scripts/knowledge_fast.py scripts/lila_web_server.py scripts/knowledge_web/app.js tests/test_knowledge_fast.py KNOWLEDGE_WEB_V19_ZH.md
    git commit -m "Improve Knowledge Agent retrieval and timeout recovery"
    git push origin main
