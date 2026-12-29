# 安装和升级 · v0.1.1

[English](INSTALL.en.md) · [中文使用说明](README.md) · [已知问题](KNOWN_ISSUES.md)

**[下载 v0.1.1 正式版 ZIP](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1.zip)** · [同批 SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/SHA256SUMS.txt) · [正式发布页](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.1)

使用带版本号的附件。请将 ZIP 和同批校验文件放进一个新目录。GitHub 自带的源代码归档有不同的摘要。验收包保留打包时的“本地候选包，尚未公开发布”说明。请以本页的版本与摘要为准。

~~~text
d8c040f2b2bf06d796ba3f84210f4279d94663c22bd81dab4b1cc2d57170a683  word-format-skill-v0.1.1.zip
~~~

安装后在虚拟环境中运行 `python scripts/main.py --version`、`python scripts/main.py --check-env` 和 `python scripts/main.py capabilities`。版本应为 `0.1.1`，`parameter_counts.total` 为 65，并提供 `word_properties`。[选区示例](references/focus.md) · [双文件交付](references/pairs.md)

## 先选安装方式

| 想做什么 | 需要什么 |
| --- | --- |
| 跑完整示例、填表、测试、检查现有 PDF | Python 3.11 或更高版本和 `requirements-full.txt`。首次安装需要能访问软件包源或有匹配的离线依赖 |
| 只检查、学习或套用已有 DOCX 结构规则 | 在下面的命令中改用 `requirements.txt`，只装 lxml。若要生成示例，再补装完整依赖 |
| 生成真实 Word 校样或转换旧 DOC | Windows、桌面 Word、可用的 PowerShell 和可信输入。PDF 检查还需要完整依赖 |
| 导入数学公式 | 基础 MathML 可指定 `--math-engine portable`。默认使用本机合法安装的 Office 转换样式表。LaTeX 输入还需单独安装 latex2mathml，详见[公式输入](references/mathinput.md) |

## Windows PowerShell

1. 将收到的 `word-format-skill-v0.1.1.zip` 和 `SHA256SUMS.txt` 放入一个新文件夹，在该文件夹打开 PowerShell。确认来源可信。校验值可识别传输损坏，不能单独证明发送者身份。
2. 先运行 `py -3.11 --version`。已装 Python 3.12 可以把下方的 `py -3.11` 换成 `py -3.12`。没有 py 启动器时先用 `python --version` 确认版本，再用 `python`。
3. 按顺序执行，每步成功后再继续。如果已有源码目录，直接在含 `SKILL.md` 的目录从创建虚拟环境那行开始。

~~~powershell
$zip = ".\word-format-skill-v0.1.1.zip"
$expected = ((Get-Content -LiteralPath .\SHA256SUMS.txt -TotalCount 1) -split '\s+')[0]
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw "ZIP checksum mismatch" }
if (Test-Path -LiteralPath .\word-format-skill) { throw "Choose an empty folder" }
Expand-Archive -LiteralPath $zip -DestinationPath .
Set-Location -LiteralPath .\word-format-skill
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-full.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/main.py --version
~~~

最后应看到 `No broken requirements found.` 和 `0.1.1`。不需要激活虚拟环境，也不需要修改系统执行策略。接着运行[中文合成示例](README.md)。初检有 11 处预设差异，处理后应显示“范围内通过”。只装核心依赖时可先用 `.\.venv\Scripts\python.exe scripts/main.py --help` 检查入口。

## macOS 和 Linux

以下是命令行结构处理的参考步骤，已在 WSL2 的 Ubuntu 22.04 上复测核心功能，macOS 未实测。先在仅存放本版 ZIP 和校验文件的新目录中核对摘要。macOS 可运行 `shasum -a 256 -c SHA256SUMS.txt`，Linux 可运行 `sha256sum -c SHA256SUMS.txt`。校验通过且 Python 至少为 3.11 再继续。

~~~sh
python3 --version
python3 -m zipfile -e word-format-skill-v0.1.1.zip .
cd word-format-skill
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-full.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/main.py --version
~~~

使用说明里每条 Windows 命令开头的解释器路径换成 `.venv/bin/python`。Word 桌面自动化仅在 Windows 提供。

## Linux 可选校样引擎

仅在本地可信稿件上启用。安装 LibreOffice Writer、配套的 Python UNO 桥和文档所需字体。Ubuntu 系统软件包常用 `libreoffice-writer` 和 `python3-uno`。使用数学公式时另查 Math 组件。先验证 `soffice --version` 和 `/usr/bin/python3 -c "import uno"`。若使用发行商自带的解释器，请将下面的路径改为可导入 uno 的实际路径。请先完成上述完整依赖安装。

~~~sh
.venv/bin/python scripts/main.py --check-env --uno-python /usr/bin/python3
.venv/bin/python scripts/main.py finish draft.docx --require-toc --renderer libreoffice --uno-python /usr/bin/python3 --render --trusted --strict --out linux-proof
~~~

此例只检查已有目录。退出码 2 时请打开 `linux-proof/report.html`，核对 `proof.pdf` 和 `pagination.json`。[新建、更新及校验目录](references/delivery.md)。

## 在 Codex 中使用，可选

先在上面独立安装的目录中跑通示例。仅需命令行可跳过此节。

1. 参考 [OpenAI 技能说明](https://learn.chatgpt.com/docs/build-skills)，选择一个位置。仅在某项目使用可选项目下的 `.agents/skills/`，跨项目使用可选个人目录 `$HOME/.agents/skills/`。检查是否已有同名技能，避免两个版本同时被选中。
2. 从原 ZIP 另解压一份干净目录，使相对路径正好是 `word-format-skill/SKILL.md`。请勿复制刚才运行示例的目录，其中可能已有环境、日志和文稿。
3. 在 Codex CLI 中用 `/skills` 检查，或输入 `$word-format-skill` 选择。如果未出现，检查目录嵌套后重启客户端。识别技能与安装 Python 依赖是两步。若默认解释器缺少依赖，请在请求中指定上面虚拟环境内 Python 的绝对路径。
4. 先用合成稿试一次。示例请求如下。

> 使用 $word-format-skill，只检查我提供的示例稿，按提供的模板建一个新版本。先报告命令行工具版本，再列出不符合项和需要人工判断的地方。输出放在项目的新目录，不改原件，不启动 Word。

## 升级与回退

- 在新目录解压、创建新环境，先运行 `--version` 和合成示例。保留旧目录、模板库、计划和输入。用模板库副本进行第一次只读检查，确认新旧结果差异。
- 使用 Codex 时先备份现有技能并移出扫描位置，再放入新技能目录。若要回退，恢复旧目录并重新选择其解释器。不要把两个版本的文件混合覆盖。
- 结构变更后的段号和表号可能变化，旧计划只作参考。重新检查映射后再写入。卸载时先确认私有稿件、输出和模板库另有保存，再移走对应技能目录和专用环境。
- 遇到安装失败请参见[排查表](KNOWN_ISSUES.md)和[反馈步骤](FEEDBACK.md)。

安装完整依赖后，`python examples/focus_demo.py demo-selection` 可生成两份合成稿及其选区。Windows 用 `python tools/check_rounds.py --renderer word --trusted --out rounds-word` 连续渲染三轮。Linux 把 `word` 改为 `libreoffice`，必要时用 `--uno-python` 指定配套解释器。另行核实字体与 Writer、Math 组件。包内不含字体、Office 软件或第三方依赖包。

## 用独立测试稿复验

下载本版的[可选测试包](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1-regression-only.zip)，与技能分开解压。先核对[两份校验值和运行方法](RELEASE.md)。如 `--check-env --uno-python` 报告 `unavailable`，先确认指定的 Python 能导入 `uno`。能导入后仍需实际导出并查看 PDF。
