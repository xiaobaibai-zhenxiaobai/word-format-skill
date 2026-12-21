# Word Format Skill · v0.1.0-beta.1

[English](README.en.md) · [安装与升级](INSTALL.md) · [版本记录](CHANGELOG.md) · [已知问题](KNOWN_ISSUES.md) · [反馈](FEEDBACK.md)

[下载预发布版与校验文件](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) · [提交普通问题或建议](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose) · [报告安全问题](SECURITY.md)

从一份 Word 模板提取规则，检查另一份文稿，按指定范围生成新的 DOCX 和中英文报告。可直接使用命令行，也可作为 Codex 技能。用本机脚本检查文档结构不需要 Word、账号或网络服务。

**第一次试用请先跑合成示例。** 这个 Beta 适合模板学习、只读检查和按属性调整。请保留原件，准备打印或提交时在目标软件中核对分页和引用。

## 先看一次完整流程

按[安装教程](INSTALL.md)装好完整依赖后，在含 `SKILL.md` 的目录运行下面的 PowerShell 命令。macOS 或 Linux 把每行开头的解释器路径换成 `.venv/bin/python`。示例不读取你的文档。以下每个新目录和模板版本只能创建一次。

~~~powershell
.\.venv\Scripts\python.exe examples/make_demo.py artifacts/demo-zh --language zh
.\.venv\Scripts\python.exe scripts/main.py inspect artifacts/demo-zh/draft.docx --out outputs/zh-inspect
.\.venv\Scripts\python.exe scripts/main.py learn artifacts/demo-zh/template.docx --library library --name demo-zh --kind business --version v1
.\.venv\Scripts\python.exe scripts/main.py audit artifacts/demo-zh/draft.docx --profile library/demo-zh/v1 --out outputs/zh-before
.\.venv\Scripts\python.exe scripts/main.py apply artifacts/demo-zh/draft.docx --profile library/demo-zh/v1 --layout --out outputs/zh-after --strict
~~~

1. 在 `outputs/zh-inspect/inspection.json` 查看识别结果。`learn` 把样本中的一致规则存入 `library/demo-zh/v1`。
2. 打开 `outputs/zh-before/report.html`。示例故意留下 11 处差异，初检应显示“未通过”。只读检查不生成改稿。
3. 打开 `outputs/zh-after/formatted.docx` 和同目录的 `report.html`。预期记录 11 处修改，复查 28 项通过，结论为“范围内通过”。原稿 `artifacts/demo-zh/draft.docx` 保持不变。

## 把流程换成自己的模板

先复制可信模板和一份测试稿，换用自己的文件路径、库名、版次和全新输出目录。带空格的路径需要引号。用 `inspect` 分别查看两份文件的段落和分节，确认封面、目录、正文、表格与附录的边界。

| 目标 | 做法 |
| --- | --- |
| 只检查 | 用 `audit` 加 `--profile` 选择规则。可加 `--all-checks` 检查六个原生专项 |
| 修正识别结果 | 编辑该输入自己的 `map.json`，保留文件摘要，用 `--map` 指定。模板和稿件不能共用段号 |
| 处理冲突 | 先看模板的 `conflicts` 和 `review`。按确认的正式要求写规则补丁，再用 `revise` 创建新版本 |
| 局部修改 | 用 `--roles h1 --only "bold,size_pt"` 限制为一级标题的粗体和字号。页面和原生改动分开做 |
| 修改页面 | `--layout` 才会写入页面几何参数。多节稿件先确认节数和顺序，再加 `--match-sections` |
| 填写固定表单 | 用 `fill` 替换双花括号槽位的单行值，输出 `filled.docx` |

同一机构不同年度、文种和版次分开保存。模板类型可用 `thesis`、`course`、`paper`、`business` 或 `generic`。纸型、字体和文献规则取决于模板和明确配置，不由地区推断。参见[模板与映射](references/profiles.md)、[属性和单位](references/styles.md)。

### 继续用示例练习

下面的命令依次列出模板、派生 v2、比较规则、只改标题、填表以及对填写后的副本设置表头和行属性。最后一步只针对合成表单。

~~~powershell
.\.venv\Scripts\python.exe scripts/main.py list --library library
.\.venv\Scripts\python.exe scripts/main.py revise library/demo-zh/v1 --rules examples/revision.json --library library --name demo-zh --version v2
.\.venv\Scripts\python.exe scripts/main.py diff library/demo-zh/v1 library/demo-zh/v2
.\.venv\Scripts\python.exe scripts/main.py apply artifacts/demo-zh/draft.docx --profile library/demo-zh/v2 --roles h1 --only "bold,size_pt" --out outputs/zh-heading
.\.venv\Scripts\python.exe scripts/main.py fill artifacts/demo-zh/form.docx --values artifacts/demo-zh/values.json --out outputs/zh-form
.\.venv\Scripts\python.exe scripts/main.py apply outputs/zh-form/filled.docx --native examples/table-flags.json --enable-native --out outputs/zh-table
~~~

## 八个专项

| 专项 | 能执行的操作 | 验收边界 |
| --- | --- | --- |
| 多级标题 | 识别 1 至 9 级，生成十进制或章式原生列表 | 含已有列表、跳级和歧义前缀时保留并提示 |
| 分节页码 | 指定分节、页码起点与格式、简单页眉、页脚 PAGE 域、部分脚尾注格式 | 不覆盖复杂多对象页眉 |
| 图表题注 | 指定题注位置、章内编号、书签和引用域 | 需确认重名、重复序号和对象关系 |
| 数学公式 | 保留原生公式，控制双制表位、编号和交叉引用，支持受限公式导入 | 符号语义、超宽公式、插件对象需要另核 |
| 表格 | 指定重复表头、禁止拆行，或对合适表格做三线表、数值对齐和续表 | 纵向合并跨表头、嵌套及超高单行不会强制重排 |
| 参考文献 | 检测条目，创建编号、书签、上标及可跳转的 REF 域 | 不代替文献真伪核验，不普遍转换文献管理插件 |
| 页面检查 | Word 副本更新常用域、重开、导出 PDF，逐页筛查缺字和异常留白等 | 不能保证检出每处遮挡、压行或缺字 |
| 兼容性 | 对比两份校样的页数、文字、坐标、字体和可见墨迹 | 必须分别取得两份校样，不能推断所有环境都一致 |

六个[原生专项](references/native.md)可以先用 `audit --native` 读计划。结构写入需要 `apply`、`--enable-native` 和对应模块的 `"apply":true`。拆表、插入分节或移动对象后，先用 `result-map.json` 和 `recheck-native.json` 复查新副本，核实新位置后再决定是否写入。

中文章号用 `chapter`，外文章号还要配置匹配的 `language`，纯数字用 `decimal`。方括号数字引文可用 `numeric`。自动引文会改成上标，行内编号和作者年份制请关闭这项转换。

### 可选的公式与校样

仅对上述可信合成稿使用下列可选命令。`math` 需要本机 Office 转换样式表。`render` 需要 Windows、PowerShell 和桌面 Word。`scan` 与 `compare` 可直接检查已有 PDF。

~~~powershell
.\.venv\Scripts\python.exe scripts/main.py math artifacts/demo-zh/math.docx --slot "{{eq}}" --formula examples/fraction.mml --out outputs/zh-math
.\.venv\Scripts\python.exe scripts/main.py render outputs/zh-table/formatted.docx --trusted --out outputs/zh-proof
.\.venv\Scripts\python.exe scripts/main.py scan outputs/zh-proof/proof.pdf --out outputs/zh-pages
~~~

跨环境比较需要把同一份稿件分别导出两份 PDF，再用 `compare first.pdf second.pdf --out outputs/compare`。参见[公式输入](references/mathinput.md)、[校样检查](references/proof.md)。

## 如何看报告

- `report.html` 和 `report.en.html` 可离线切换语言，筛选“待复核”“未实测”和“不符合”。检查原文、样式名和部分技术值保留原语言。
- 自动化可读 `report.json` 或 `report.en.json`。两者的检查编号相同。英文少数说明给出核查建议，详细依据见中文 JSON。`changes` 是操作记录，`checks` 是复查结果。
- 支持 `--strict` 的命令在范围内通过时返回 0，存在问题或证据不足时返回 2。参数错误也可能返回 2，先确认本次报告是否生成。执行错误一般返回 1。默认模式下返回 0 仍需检查结论。
- 完整报告和日志可能含原文、模板名称或路径。反馈请优先使用 `summary.json`，它只含版本、结论和计数。参见[本地反馈草稿](FEEDBACK.md)。

## 开发与分发

完整依赖安装后运行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`。测试采用合成文稿。桌面 Word 校样单独验证。发布准备见[构建与署名检查](RELEASE.md)，源码许可见 [MIT](LICENSE)。用户文档、字体、Office 资源和外部依赖未包含在源码包中。
