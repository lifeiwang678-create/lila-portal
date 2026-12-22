# LILA V18 · Knowledge Agent 网页端

适用：已经部署 V15/V16（兼容 V17 术语更新）。本包只添加新文件，不包含 index.html、data/、现有 Agent 或模型配置，不覆盖成员项目和论文记录。无需重新加载 Qwen 模型。默认只在当前电脑上可访问。

## A. Windows 本机测试

在现有 lila-portal 仓库根目录的 PowerShell 中：

    git status
    git pull origin main --no-rebase

如有冲突，停止并先处理冲突。请确认选择 V18 ZIP（文件名中有 18；下载器可能进行 URL 编码或添加副本编号），不要解压旧的全量包。

    $latestZip = Get-ChildItem "$HOME\Downloads\lila-portal-automation*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    Write-Host "Using:" $latestZip.Name
    Expand-Archive -Path $latestZip.FullName -DestinationPath . -Force
    python -m pip install -r requirements-knowledge-web.txt
    python scripts/lila_local_agent.py check
    python scripts/lila_web_server.py --root "Z:\LILA-Docs-2026-12"

等待输出 Indexed ... text chunks 及 Open http://127.0.0.1:8765/。然后在运行服务的电脑浏览器输入：

    http://127.0.0.1:8765/

输入中文或英文研究问题并点击 Ask Knowledge Agent。界面显示回答、引文编号、文档相对名称、PDF 页序号/其他格式片段定位及原文片段。Word 文档没有固定分页，此处不会自动编造页码。默认没有对话持久化，每次问题独立；服务器启动时构建内存索引，NAS 资料更新后重启服务器即可重新索引。

需保持 LM Studio 现有服务、NAS 访问和此 PowerShell 窗口可用。Ctrl+C 停止服务。电脑仅亮屏不代表一直在线：避免睡眠、重启及退出相关运行会话，按实验室政策设置。无需暴露模型接口或额外配置 GPU；现有 GPU 仍会承担问答推理。

如果端口冲突，可以使用：

    python scripts/lila_web_server.py --root "Z:\LILA-Docs-2026-12" --port 8766

然后打开 http://127.0.0.1:8766/ 。如果当前 Python 终端里的模型连接依赖临时环境变量，请在同一个终端启动服务。默认重用私有配置 ~/.lila-agent/config.json。

可选一键启动（PowerShell 文件执行策略允许时）：

    .\start_knowledge_agent.ps1

## B. 内网共享（实验室批准后）

本机验证通过不等于其他人可以访问。应向实验室管理人员确认：
- 主机可否长期运行 Python 网页服务；分配固定内网 IP / DNS 名称及允许的端口。
- 只对授权实验室成员开放防火墙访问，提供受信任、与访问主机名匹配的 HTTPS 证书。
- 建立专门的、经过人工审核的共享文档目录，保证所有获得问答访问权限的成员均有权阅读其中每一份文档。禁止直接把包含未授权文件的整个 NAS 作为共享根目录。当前索引虽然跳过名称包含 Confidential、HiLab、Archive 的路径，但名称过滤不能代替权限审核。
- 检查 LM Studio 的 API 仍然仅可通过实验室批准的连接使用，并确认服务负载与其他研究任务兼容。内部文档会被送到现有模型服务以完成推理，只能使用经过授权的模型服务。

V18 提供试点级 HTTPS 与 HTTP Basic 认证入口。默认不启用共享，拒绝使用 0.0.0.0、公网地址或缺少证书/密钥的共享选项。经过授权后，管理员根据实际主机、批准的共享目录及证书替换以下占位符（不可直接复制运行）：

    python scripts/lila_web_server.py --share --approved-shared-corpus --bind <主机内网IPv4> --port 8765 --web-host <证书对应的实验室DNS名称> --tls-cert "<证书文件绝对路径>" --tls-key "<私钥文件绝对路径>" --root "<审核通过的共享目录>"

如果证书直接覆盖主机内网 IP，可省略 --web-host。启动时交互输入至少 16 字符的高强度口令并确认，不会显示或写入 Git。授权成员使用管理员确定的 HTTPS 地址，登录用户名 lila 和私下提供的口令。证书必须受信任；不要绕过 HTTPS 证书错误。管理员批准后设置限定来源的防火墙规则，不执行任意开放公网端口的配置。

试点采用共享口令和统一文档访问范围，没有用户级 ACL、SSO、独立账户、强制审计、完整抗滥用能力或自动开机启动。若计划正式长期使用，应由管理员部署学校统一身份认证或等效的用户级权限管理。不要把认证口令、证书私钥、模型配置、私有 IP、内部 URL、内部文档或问答内容提交至公开仓库。服务器每次只接受一个问答，忙时其他请求收到 429 后可再试。服务关闭后没有问答记录由本应用持久化；LM Studio 或操作系统自身的日志行为需另行确认。

GitHub Pages 无法执行 Python 或读取 NAS，因此实际问答页由以上服务直接提供。V18 不替换 index.html，也不在公开页面硬编码本机/内网地址。在管理员确定可公开的链接方式后，可再加跳转入口；此前使用授权用户私下获得的 HTTPS 地址。

## C. GitHub 提交（本机测试完成后）

    git diff --stat
    git status
    git add scripts/lila_web_server.py scripts/knowledge_web/ requirements-knowledge-web.txt start_knowledge_agent.ps1 tests/test_knowledge_web.py KNOWLEDGE_WEB_V18_ZH.md
    git commit -m "Add local LILA Knowledge Agent browser interface"
    git push origin main

上述提交只有程序和网页代码，不包含内部文档、实际回答、模型参数或任何密钥。GitHub push 不会启动服务器，仍须在主机运行 Python 命令。

## D. 验证与限制

提供七项 web 离线测试，包含真实 V16 Agent 循环配合模拟模型、证据引用、HTTPS 共享模式配置及认证、请求边界、单任务限制和错误信息隐藏。可选测试：

    python -m pip install httpx
    python -m unittest discover -s tests -v

未在实际实验室服务器、真实 GPU、NAS 或校园网络上运行；共享模式实际证书及防火墙需管理员现场验证。没有改变现有 Agent 的关键词检索实现或引用验证机制；文档质量和检索覆盖仍影响回答，PDF 页码使用 PDF 文件的页序号，与印刷页码可能不同。
