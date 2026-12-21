# LILA Portal V15：实验室本地 LLM Agent 配置

本版本基于 V14 增量升级。保留原有概念、模拟器、文献库、研究进度、GitHub Actions 与素材路径；新增本地 LLM Agent 和人工审核后的公开文献推荐面板。

## 1. 更新网站（Windows PowerShell）

在已有本地 Git 仓库根目录中执行。不要在空目录单独解压本代码包；图片和视频保留在原仓库。

    git status
    git pull origin main --no-rebase
    $latestZip = Get-ChildItem "$HOME\Downloads\lila-portal-automation*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    Write-Host "Using:" $latestZip.Name
    Expand-Archive -Path $latestZip.FullName -DestinationPath . -Force
    git status
    git add .
    git commit -m "Add bounded local LLM research agents and portal review panel"
    git push origin main

如果 pull 有冲突，先解决冲突，避免直接覆盖未提交的工作。确认选中 V15 压缩包。上述操作只部署网页和代码，不会自动启动实验室 GPU，也不会将模型 API 暴露到互联网。GitHub Pages 生效后，进入 Team & Papers → Portal Agents，可看到新增的 Local LLM Research Agents 面板。

## 2. 绑定实验室已有的模型服务

需要 Python 3.10+，以及实验室内已经启动且能够访问的 OpenAI-compatible chat 服务。可复用现有模型服务（例如 vLLM 的兼容 API，或 Ollama 的兼容 API）。不是安装一个新模型的脚本。

以下地址仅为示例：
- 同一台电脑的本地服务： http://127.0.0.1:8000/v1
- 若现有 Ollama 服务： http://127.0.0.1:11434/v1
- 实验室局域网中的服务： http://192.168.x.x:端口/v1 （改成真实私有 IP）

模型名必须是当前服务实际提供的模型 ID，不能用猜测的名字。

PowerShell 临时配置（在运行 Agent 的电脑上）：

    $env:LILA_LLM_BASE_URL = "http://127.0.0.1:8000/v1"
    $env:LILA_LLM_MODEL = "YOUR_SERVED_MODEL_ID"
    # 如果本地服务要求 token，单独设置 LILA_LLM_API_KEY，不要提交到 Git。
    python scripts/lila_local_agent.py check

若服务提供 /models 接口，可以先查看实际模型：

    Invoke-RestMethod "$env:LILA_LLM_BASE_URL/models" | ConvertTo-Json -Depth 5

如果要求认证，需要由实验室管理员按实际配置提供 token。勿把 token、内网 IP 或模型配置写入 index.html、GitHub 仓库或 public JSON。

若希望跨终端保存配置，在 USERPROFILE 下建立私有配置（不在 Git 仓库中）：

    New-Item -ItemType Directory -Force "$HOME\.lila-agent" | Out-Null
    if (!(Test-Path "$HOME\.lila-agent\config.json")) { Copy-Item agent_config.example.json "$HOME\.lila-agent\config.json" }
    notepad "$HOME\.lila-agent\config.json"
    python scripts/lila_local_agent.py check

填写真实 base_url 和 model。环境变量优先于此私有配置。默认仅允许 localhost/回环或私有 IP，并禁止重定向与代理。即使是私有 IP，也只有在实验室授权且确认接收端属于实验室时才能发送内部文档；敏感材料优先使用同机回环地址。若使用局域网 HTTP，请遵循实验室安全规则，不用于不可信网络。

## 3. Knowledge Agent（局域网/本机私有文档问答）

PDF 解析需要安装 pypdf；DOCX、TXT、MD 使用 Python 标准库。只有文本提取，无内置 OCR；不读取视频、旧 DOC 或图片。

    python -m pip install pypdf

在能访问 NAS 且有权限的实验室电脑上运行（示例采用 PPT 中的 NAS 目录，请按真实映射盘调整）：

    python scripts/lila_local_agent.py knowledge --root "Z:\LILA-Docs-2026-12\01_LILA_Core" --root "Z:\LILA-Docs-2026-12\02_LILA_Survey_and_PartIII" --question "Give an integrated overview of LILA, including the vision, architecture, collaboration workflow, I/P/R and current limitations."

模型决定检索词、从文档中查找证据、决定是否补充检索，最后返回引用 ID。每次最多三次检索；当前为轻量词法检索 RAG，并非向量数据库或精确事实验证系统。词法相关性、文档内容覆盖、引用与回答的实际语义关系仍需要人工核对。知识问答结果和证据保存在用户目录：

    Get-Content "$HOME\.lila-agent\reports\knowledge_latest.json" -Encoding UTF8

默认排除 HiLab/Confidential 和 Archive 路径。如果获得明确内部授权，才可以通过额外的 --include-confidential 参数允许本地读取 HiLab；输出仍为私有文件，不要上传到公共仓库。不要把该文件复制到项目目录。

## 4. Literature Agent · Paper Scout（本地 LLM）

该任务调用公开 arXiv 搜索；目标必须是公开研究主题，不要输入内部文档、未发表研究细节或个人信息。

    python scripts/lila_local_agent.py paper

也可以指定公开研究方向：

    python scripts/lila_local_agent.py paper --goal "Search public studies on uncertainty-aware wearable human-state inference and selective prediction."

LLM 根据检索结果决定下一次检索或结束；最多三次搜索、五篇候选推荐，推荐 ID 必须真实出现在本次检索结果中，并排除现有 Feed 的重复标题/链接。搜索基于题名和摘要，非全文审阅。原有规则驱动 Paper Scout 与定时任务继续正常运行。

查看私有草稿（含摘要、检索轨迹、推荐理由）：

    Get-Content "$HOME\.lila-agent\reports\paper_latest.json" -Encoding UTF8

确认每条理由准确、内容允许公开、没有保密信息之后，才运行：

    python scripts/lila_local_agent.py publish-paper --approve
    git diff -- data/local_agent_papers.json
    git add data/local_agent_papers.json
    git commit -m "Publish reviewed local LLM paper recommendations"
    git push origin main

publish-paper 仅当明确 --approve 时生成公开 JSON，且只输出公开论文题名、arXiv URL、日期、推荐理由和发布时间，不包含目标、全文摘要、模型地址、密钥、证据或私有日志。它不会自动 push，也不会改动既有 data/feed.json。新面板的 Refresh 只读取已发布报告，不会直接触发 GPU。

## 5. 自动运行与安全边界

- GitHub Pages 为静态网站；本版本没有添加可从公网调用模型的后端。
- 网页更新不意味着模型已经运行。本地模型启动、权限和 GPU 可用性需要在实验室电脑上验证。
- 不会自动配置 Windows 任务计划程序。后续可在管理员同意后定时运行 paper 命令，草稿仍需人工审批。原 GitHub Actions 保持不变。
- LLM 只能通过验证后的 JSON 选择指定工具，不能执行任意 Shell、写入 NAS、修改网页或自动推送 Git。
- 本版本不提供对文档内容正确性的保证；需要检查证据和模型输出。
- 需要模型支持普通 chat completion 和可靠的 JSON 输出；解析不成功会停止，不会假装执行成功。使用较小模型或 4-bit 模型时尤其需要测试动作选择稳定性。

## 6. 测试与排障

运行离线测试：

    python -m unittest discover -s tests -v

测试使用模拟模型响应和测试用本地 HTTP 服务，不需要 GPU 或 API 套餐。它们覆盖动作路径、拒绝未授权操作、查询预算、引用验证、私有目录、公开投影以及本地接口。实际 Qwen 推理、NAS 文档覆盖和 arXiv 网络连接需要在实验室运行验证。

常见问题：
- 连接失败：确认服务已启动、端口和模型名正确。
- 响应不是 JSON：检查模型模板、输出长度/上下文长度，或使用更适合结构化输出的模型。
- 没有可读取文档：检查 NAS 盘符、权限、pypdf 和是否为扫描件。
- 页面显示未发布：这是正常初始状态；需实际运行并人工审核公开报告。

可选：如果电脑安装了 Node.js，运行 node tests/test_portal_panel.js 检查新增面板的三语显示、发布状态、非法 ID 和失败处理（DOM 模拟测试，非完整浏览器渲染）。

## V16 增量修复（LM Studio JSON 动作格式）

本补丁适用于已部署 V15 的仓库，只覆盖 Agent 运行文件、示例配置、测试和本说明；不覆盖 index.html、data/ 或 GitHub Actions。

V15 的普通连接测试只验证聊天接口可调用。V16 新增结构化动作测试：

    python scripts/lila_local_agent.py check-json

通过后再运行：

    python scripts/lila_local_agent.py paper

兼容 LM Studio 的 response_format / JSON Schema（用于限定动作格式），默认 auto；若模型端返回 HTTP 400/422 表示拒绝 schema，则自动尝试一次普通提示格式。通过私有配置中的 structured_output 或 LILA_LLM_STRUCTURED_OUTPUT 环境变量可设置 auto / required / off。网页或 Git 不需要公开内网地址和 API key。

默认输出预算提高至 4096，格式失败时仅重试一次并适当提高输出预算；不完整 JSON、未闭合推理块、歧义动作及非许可动作不会执行。如果仍失败，查看私有诊断（仅记录模型回答内容、完成原因和 token 统计，不发送远程服务、不写入项目目录）：

    Get-Content "$HOME\.lila-agent\reports\last_model_response.json" -Encoding UTF8

如果诊断来自知识 Agent，禁止直接发送包含内部材料内容的日志至公开渠道。不要提交该目录。真实本地模型及 LM Studio 服务器版本的兼容性仍需要在实验室验证。
