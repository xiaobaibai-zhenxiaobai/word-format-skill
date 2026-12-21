# Word Format Skill · Word 模板排版与校样

**v0.1.0-beta.2 本地候选版，尚未发布。** [Linux 与复杂模板操作指南](references/portable.md)涵盖环境自检、代表段落选样、文档绑定计划、页眉页脚、基础 MathML 和封面检查。下方下载入口仍指向已发布的 Beta 1。

新版支持保护疑似前置页和识别已确认的数字加点章号。用 LibreOffice 导出时，建议先跑[六组公式对照](references/portable.md#libreoffice-math)，检查缺失 Math 组件造成的公式空白。

**给它一份学校、期刊或公司的 Word 模板，先看自己的稿件差在哪里，再选要改的部分。** 可以只改一级标题的字号，也可以按计划处理整篇论文的编号、题注和交叉引用。修改写入新副本，工具会重新打开副本检查结果。

[English](README.en.md) · [安装与升级](INSTALL.md) · [版本记录](CHANGELOG.md) · [已知问题](KNOWN_ISSUES.md) · [反馈](FEEDBACK.md)

[下载 v0.1.0-beta.1 与校验文件](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) · [试跑示例](#先看一次完整流程) · [提交问题或建议](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose) · [报告安全问题](SECURITY.md)

可以在 [Codex 里直接描述任务](#在-codex-里可以这样说)，也可以运行本地命令行。装好依赖后，命令行提取模板、检查 DOCX 结构和调整常规格式无需安装 Word、登录账号或联网。检查结果可在[中英文离线报告](#如何看报告)中查看。

## 修改前后对比

[公式](#可编辑公式与编号) · [跨页续表](#跨页续表) · [文献跳转](#参考文献跳转) · [双语报告](#双语检查报告) · [查看全部功能](#从你的排版任务开始)

前三组图截自同一份合成测量报告修改前后的桌面 Word 导出校样。色框和箭头是对照标记，文档中没有这些标记。

### 可编辑公式与编号

本章第一条公式原来手写为（1.9）。按章编号后，公式居中，右侧编号和正文引用同时变为（1.1）。分式、横线和下标仍可在 Word 公式编辑器中修改。

![Word 公式修改前后对比。左侧公式靠左且紧跟手写编号，右侧公式居中，编号靠右，与正文中的式（1.1）一致。](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/equation-zh.png)

### 跨页续表

第 2 页以 S05 结束。按校样确认从 S06 起拆表后，第 3 页自动补上“续表 1.1”和四列表头，保留全部十行数据。

![表格跨页前后对比。原稿第 3 页只有数据行，修改后同一批数据上方有续表标题和重复的表头，表格采用三线表样式。](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/table-zh.png)

### 参考文献跳转

正文最先引用的《网格布点指南》从第 2 条移到第 1 条，手打的序号变为带链接的上标。在 Windows 版 Word 中，按住 Ctrl 单击上标即可跳到文末对应条目。下图用箭头标出第一条链接的目标。

![参考文献按首引顺序重排，正文中的手打序号 2 改成上标 1，箭头指向第一条文献《网格布点指南》。](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/references-zh.png)

### 双语检查报告

下面是[“旧书交换记录”示例](#先看一次完整流程)的离线 HTML 报告节选。初检发现 11 处差异，修改后 28 项在范围内通过。两次都搜索 `style.size_pt`，就能对照标题从 12 磅改为 16 磅、正文从 10 磅改为 12 磅的结果。每次检查都提供中英文两个版本。

![中文初检报告显示标题和正文字号不符，英文复查报告显示两者均达到目标值，所有 28 项检查通过。](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/reports-zh.png)

## 从你的排版任务开始

| 你手头的任务 | 可以怎么做 |
| --- | --- |
| 学校给了一份范文，要按它排论文 | 从 DOCX 或 DOTX 追溯样式继承，分别提取中英文摘要、关键词、各级标题、正文和参考文献等格式。样本相互矛盾时，保留分歧供你核对 |
| 导师只要求调整标题，其他地方已经定稿 | 指定段落类型和属性，单独调整字体、字号、粗体、行距、缩进或段前段后间距。可在映射中标出需要保护的前置段落 |
| 同一模板要反复用，还要区分不同年份 | 保存多个规则版本，比较新旧要求，按正式规范修订其中几项。可在 `evidence.json` 里追查每条规则的样本取值 |
| 每月都要交同一张报表 | 用数据填写正文和表格里的 `{{月份}}` 等单行占位符。可分别学习指定表格的表头和数据行格式 |
| 交稿前只想找问题 | 先做只读检查，按位置查看实际值、目标值和待复核项。需要看分页时，再逐页检查 PDF，或对比两台电脑导出的校样 |

**同一句话里只有几个词加粗，统一字号会怎样？** 如果这段文字字号一致、粗细混用，即使同时要求统一字号和粗细，常规排版也只调整字号，保留局部加粗并把粗细列为待复核。[查看混合格式与继承规则](references/styles.md)

## 六个 Word 原生专项

| 专项 | 能做什么 | 哪些地方要确认 |
| --- | --- | --- |
| 多级标题 | 把手打的 `第1章`、`1.1` 等转成 Word 的 1–9 级自动编号和大纲级别。章号支持中、英、德、法、西、意六种语言 | 已有列表、缺少上级的标题和附录编号要单独核对 |
| 分节与页码 | 让前言用罗马数字、正文从 1 开始。按节设置纸张、方向、边距、章名页眉和页脚页码域，也可调整脚注和尾注字体 | 核对分节位置、页眉继承和首页设置，复杂页眉保留 |
| 图表题注 | 检查图题在下、表题在上，按章为图和表分别编号，用书签和 Word 交叉引用把正文的“见图 2-3”连到题注 | 重号要指定引用目标，移动仅限明确选中的简单相邻对象 |
| 数学公式 | 保留可编辑的 Word 公式，设置公式居中、编号靠右和正文引用。也可从 MathML 或受支持的 LaTeX 导入公式 | 基础 MathML 可用 portable。默认转换需本机 Office 样式表，长公式要检查是否与编号重叠 |
| 三线表与续表 | 重复表头、禁止跨页拆行，为选定数据表设置三线表、列宽和小数点对齐，从指定行开始生成续表 | 重排适用于简单矩形表。合并、嵌套及跨页效果需另核 |
| 参考文献 | 查找重复、未引用条目和首引顺序问题。可按首次引用重排数字型书目，让正文上标跳转到对应条目 | 转换前确认引文范围。作者年份制和文献管理插件另行处理，来源真实性需人工核实 |

这六项都可以先做只读检查。写入前需要明确选择专项和范围，详见[如何启用原生专项](#如何启用原生专项)。

## 两种 PDF 校样检查

- **看一份稿件的每一页。** `scan` 按页标出疑似缺字、域错误、文字或图片越界、空页、异常留白、标题与下文分离等问题，方便回到原页核实。
- **看同一稿件在两套环境里的差异。** `compare` 对比两份独立导出的 PDF，检查页数、纸张尺寸、文字、字体、字符位置和页面图像。即使文字相同，也能检查位置变化。

已有 PDF 可直接检查。需要从可信文稿生成校样时，`render` 在 Windows 上调用桌面 Word，在临时副本中更新常用域、保存、重开并导出 PDF。**结构检查通过后，提交或打印前仍要在目标软件中核对分页和引用。**

### 在 Codex 里可以这样说

> 用 Word Format Skill 对照《论文模板.dotx》检查《初稿.docx》。先列出模板里相互矛盾的要求，再给我一份按段落定位的差异报告，暂时不要改稿。

> 只把一级标题的字号和加粗改成模板要求，保留正文、封面和页码。另存副本，告诉我哪些地方改了，哪些还要我确认。

> 比较同一份报告在办公室和家里导出的两份 PDF，列出分页、字体或文字位置发生变化的页码。

<details>
<summary>按任务查找全部 13 个命令</summary>

| 任务 | 命令 |
| --- | --- |
| 识别段落、表格和分节，提取规则 | `inspect` · `learn` |
| 列出版本、修订规则、比较版本 | `list` · `revise` · `diff` |
| 只读检查、生成副本并复查 | `audit` · `apply` |
| 填写表单、插入可编辑公式 | `fill` · `math` |
| 用 Windows 桌面 Word 转换可信旧式 DOC、导出校样 | `convert` · `render` |
| 逐页检查、比较两份 PDF | `scan` · `compare` |

</details>

## 先看一次完整流程

随附的“旧书交换记录”示例会生成一份模板和一份故意排错的初稿。初检能找到 **11 处差异**，按模板写入副本后，**11 处修改、28 项复查通过**。下面是其中几项。

| 位置 | 初稿 | 按模板修改后 |
| --- | --- | --- |
| 一级标题“旧书交换记录” | 仿宋，12 磅，常规 | 黑体，16 磅，加粗 |
| 两段正文 | 仿宋，10 磅，首行缩进 20 磅 | 宋体，12 磅，首行缩进 24 磅 |
| 第 1 节左边距 | 约 20 毫米 | 约 30 毫米，需启用 `--layout` |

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

## 如何启用原生专项

六个[原生专项](references/native.md)可以先用 `audit --native` 读计划。结构写入需要 `apply`、`--enable-native` 和对应模块的 `"apply":true`。拆表、插入分节或移动对象后，先用 `result-map.json` 和 `recheck-native.json` 复查新副本，核实新位置后再决定是否写入。

中文章号用 `chapter`，外文章号还要配置匹配的 `language`，纯数字用 `decimal`。方括号数字引文可用 `numeric`。自动引文会改成上标，行内编号和作者年份制请关闭这项转换。

### 可选的公式与校样

仅对上述可信合成稿使用下列可选命令。`math` 默认使用本机 Office 转换样式表，基础 MathML 可加 `--math-engine portable`。`render` 需要 Windows、PowerShell 和桌面 Word。`scan` 与 `compare` 可直接检查已有 PDF。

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
- 完整报告和日志可能含原文、模板名称或路径。反馈请优先使用 `summary.json`，它只含版本、结论、计数及适用的固定风险代码。参见[本地反馈草稿](FEEDBACK.md)。

## 开发与分发

**Beta 实测范围**　从 GitHub 下载的 v0.1.0-beta.1 在 Windows 的 Python 3.11 和 3.12 环境中各通过 207 项测试。另一份合成稿同时启用六个原生专项，每轮按新映射复查，连续三轮分别修改 15、0、0 处。桌面 Word 16 导出的两页校样仍有一处首页留白被标为需复核。其他环境的分页效果请用自己的文件验证。

完整依赖安装后运行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`。测试采用合成文稿。桌面 Word 校样单独验证。发布准备见[构建与署名检查](RELEASE.md)，源码许可见 [MIT](LICENSE)。用户文档、字体、Office 资源和外部依赖未包含在源码包中。
