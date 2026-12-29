# Word Format Skill · Word 模板排版与校样

[English](README.en.md) · [安装与升级](INSTALL.md) · [更新记录](CHANGELOG.md) · [局部排版示例](references/focus.md) · [双文件交付](references/pairs.md)

**给一份 Word 范文，找出稿件和模板的差别，再只改你指定的部分。** 可以只改第一张表的表头底色，也可以把整篇论文的多级标题、图表题注、公式编号、跨页续表和文献引用连起来。工具保留原稿，另存 DOCX，重新打开副本逐项复查，并生成可搜索的中英文报告。

**v0.1.1 · 本地候选包，尚未发布。** 上一公开版本为 [v0.1.0](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0)。请按本包内的[安装说明](INSTALL.md)核对版本。

## 题注改了，正文里的“见表 1”也会跟着变吗？

以“表 1 试验结果”为例。确认章号和题注后，工具可以把它转换为“表 1-1 试验结果”，并将正文“见表 1”中的数字绑定为 Word 引用域。像“表 1 为本次实验的汇总数据”这样的说明句按正文处理。出现重号、范围引用或旧号找不到目标时，工具保留待确认的提及并在报告中标出。复查时同时核对原句、编号书签和编辑器刷新后的值。像“表 1–3”“式（1）至（3）”这样的范围保留原文供复核。单数形式的“表 1-3”按章内号识别。

- **先确定改哪里。** `inspect` 给出可选的标题映射、受保护的前置段范围、候选正文样本和六项专项的对象数。`guidance.json` 不包含段落原文。空模板会提示缺少样本。混合字号、程序代码和强调部分按各自风险处理。
- **独立检查交付。** `finish` 可承接上一步报告，排查未绑定引用和疑似正文误编号，按 PDF 的标题落点验证简单静态目录页码。显式 `--fit-images` 等比缩小超出版心的独立行内图，`--fix-images` 处理固定行距裁图。
- **检查真实运行环境。** Linux 自检会尝试加载 UNO。`verify-pair` 分开显示文件完整性、原结论和引用风险。`compat` 对比同一份 DOCX 在 Word 和 Writer 中的分页、编号、位置和字体。检查未完成时报告醒目标记“仅供复核”。

按[原生专项](references/native.md)、[校样检查](references/delivery.md)和[配套交付](references/pairs.md)操作。请保留原稿、计划和各步报告。

## 只改一个数字，如何确认周围都没动

- **题注和公式按章核号。** 两章各两张表，第二章从“表 2-1”开始。交付前核对 Word 保存后的编号或 Writer 导出时读到的书签和正文引用，识别标题文字混入章号、旧域连续计数等差异。英文标题带冒号时可按需[确认数字前缀](references/native.md)。

- **8 项字符效果。** 只把 H2O 中的 2 设成下标，保留旁边的文字和强调。单删线与双删线、上下标、全部大写与小型大写分别切换。单独设置字符纯色底纹，也可以只改下划线颜色，保留原有线型。
- **10 项表格设置。** 分开设置表格默认的上、下、左、右内边距和单个物理格的四边覆盖。分清继承与明确的零值。还可以把重复表头行数、允许跨页断行存进模板，每次用当前稿件的选区定位。
- **6 项精细控制。** 为一个术语加边框、分别打开自动段前和段后间距、在已编号的节中跳过某段行号，或把指定节的内容垂直居中。关闭自定义样式的拼写与语法检查前，先核对所有受影响的段落。[试跑六项示例](references/advanced.md)。
- **一份 Word 配一份 PDF。** 对可信副本运行 `finish --deliver --render --trusted --strict`。即使没有改动，也会同时得到 `formatted.docx`、`proof.pdf`、中英文检查报告、分页记录和交付清单。`verify-pair` 检查文件是否被替换，并保留原结论。
- **同稿跨平台核验。** `compat` 对比同一份最终 DOCX 在 Word 和 Linux LibreOffice 中的页数、逐页画面、文字位置、字体、目录、表格和来源页。单端通过只覆盖该环境，手机和 WPS 需另测。

先运行 `python examples/focus_demo.py demo-selection`，再按[选区示例](references/focus.md)试用首批 18 项。另用 `python tools/check_extended.py --out trial-structure` 检查新增的 6 项。合计 24 个 Word 属性入口使用 21 个选区参数，其中三对字符效果互斥，两项行设置复用已有表格专项。原有的 34 项可写样式参数和 10 项页面参数仍独立使用。

想核对某项设置时，运行 `python scripts/main.py capabilities`，按 Word 属性名查 `word_properties`。本版有 **65 个可写规则键，对应 67 个 Word 属性入口**。例如，同一个行距入口按磅值或倍数分别设置，单删线与双删线则共用一个互斥参数。不同入口的取值和适用范围见[覆盖说明](references/coverage.md)。

同一份稿子换软件后，整页前移也可能保留原来的印刷页码。`compat` 现在把目录所在页、正文实际位置和印刷页码分别列出，另列证据不足的条目。校样还会提示分节居中、跨节行号和样式校对风险。

[目录实测](#页码排得齐为什么还是错的) · [看修改前后](#修改前后对比) · [只改表头的例子](#只改表头的底色和垂直对齐) · [六个 Word 原生专项](#六个-word-原生专项) · [在 Codex 里使用](#在-codex-里可以这样说) · [跨平台指南](references/portable.md)

## 页码排得齐，为什么还是错的？

同一份五页合成报告，16 个小节分布在第 2–5 页。直接导出时，目录的右边缘很整齐，却把每一项都标成了第 1 页。用 Beta 4 在 Linux 上刷新原生目录后，16 条页码逐项对上了正文。以下截图取自两个实际导出的 PDF。

| 直接导出，保留旧页码 | 更新索引并核对正文后 |
| --- | --- |
| [![16 条目录均指向第 1 页](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-before.png)](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-before.png) | [![同一稿件的目录更新为第 2 至 5 页](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-after.png)](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-after.png) |

## 从模板到可交付的 Word 和 PDF

- **目录与页码。** 从已确认的目录标题和一至三级大纲创建可更新的 Word 目录，也可转换与正文逐条一致的简单静态目录。保留层级缩进，单独统一页码右端。能读出 LibreOffice 回存到内容控件中的目录条目，保持正文原段号。
- **图片和资料来源。** 定位固定行距压住的独立行内图，改为保留原磅值的最小行距。保留图片尺寸，检查图片、图题、表尾与紧邻资料来源是否在同一页。复杂图文混排交给人工确认。
- **短表和长表。** 指定短表尽量整表同页。长表可重复表头、保护单行、指定续表拆分点。校样会记录表格实际起止页，便于检查是否有表头丢失、截字或来源落单。
- **复杂模板。** 追溯基础样式，区分封面字段、评语、签字区与正文数据表。遇到连续的多级数字标题时，`inspect` 可给出绑定本稿的 `suggested-map.json`。确认后再用 `--map`，避免把表单当成正文样式来源，或让文献样式覆盖附录。
- **可核对的交付记录。** `TOC.native` 查目录域，`TOC.refresh` 查刷新前后的标题和缓存，`TOC.pages` 对照 PDF 目录、正文标题和印刷页码。`pagination.json` 记录每项的核验依据、物理页和文件摘要。只扫描 PDF 无法证明目录目标正确。

**Beta 4 基线，同一真实报告分别连续排版三轮。** Windows Word 得到 33 页，Linux LibreOffice 得到 34 页。两端各有 **46/46** 条目录与本机正文相符，其中 3 项的印刷页码因环境而异。三轮修改数均为 **54 → 0 → 0**，每个环境内的三份 DOCX 逐字节相同。校样仍查出留白，Linux 还提示封面拆页及空白页。交付前应以目标软件为准。

### 用可信副本试一次

已安装完整依赖并进入技能目录后，在虚拟环境中选择对应的一行。示例检查带原生目录的文件，保留输入，每次使用新的输出目录。

~~~sh
# Windows + desktop Word
python scripts/main.py finish draft.docx --require-toc --render --trusted --strict --out proof-word
# Linux + LibreOffice Writer + Python UNO
python scripts/main.py finish draft.docx --require-toc --renderer libreoffice --render --trusted --strict --out proof-linux
~~~

获准修改副本后，才加 `--native-toc` 同步简单数字页码。空目录首次另加 `--insert-toc-after N`，N 取自本稿已核实的目录标题段号。可单独选择 `--align-toc`、`--fix-images`、`--bind-sources` 或 `--keep-tables`。先读[参数、限制与验收步骤](references/delivery.md)。严格模式返回 2 表示仍有失败、待复核或证据不足的项目，请打开 `report.html` 查看。

### 手机上看起来错位怎么办？

先将原始 DOCX 下载到手机，在 [Word 的打印布局](https://support.microsoft.com/zh-cn/word/use-word-views-to-read-or-edit-your-document) 中查看，或关闭 [WPS 的适应手机](https://www.wps.cn/learning/course/detail/id/12870)。聊天预览、窄屏重排或缺少原字体都可能改变显示。交付时建议同时提供可编辑 DOCX 和在目标软件里核对过的 PDF。若 PDF 也出现裁切，请回到原稿检查图片行距、表格和分页。

## 常用排版场景

| 排版任务 | 可以直接做什么 |
| --- | --- |
| 论文交稿 | 从 DOCX 或 DOTX 追溯样式继承，按章节学习标题、正文、摘要和题注的规则。处理手打章号、可编辑公式、图表交叉引用和可跳转的数字文献上标 |
| 课程与商务报告 | 标记封面、评语和签字页的保护范围。批量统一标题和正文，保留段内不同的强调及科学记号，填写表格和普通页眉页脚中的固定槽位 |
| 报表与长表 | 指定表号和表头行数，分开控制表头与数据行的底纹、边框和垂直对齐。按需启用重复表头、三线表、小数点对齐或按确认的行号生成续表 |
| 交付验收 | 按段落、单元格和页码核对实际值与目标值。筛查 PDF 遮挡、越界表线和疑似封面拆页，比较同一稿件在两套环境中的分页、文字位置与字体 |

**实测一张 82 行长表。** 把段落和单元格格式与重复表头、禁止跨页拆行一起处理，连续三轮的修改数为 **8 → 0 → 0**。桌面 Word 重开并导出 4 页，四页均保留蓝底表头，80 条编号明细顺序完整。分页仍需在交付软件中复核。

安装依赖后，可在本地离线学习模板、排版、检查已有 PDF。通过桌面 Word 刷新域和导出校样需要 Windows。[已知问题](KNOWN_ISSUES.md) · [提交问题或建议](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose) · [私密安全反馈](SECURITY.md)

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

## 只改表头的底色和垂直对齐

假设模板和初稿的第一张表都用首行作表头。模板中，非空、未合并的表头格直接设置了浅蓝底色和垂直居中。按[安装教程](INSTALL.md)准备好环境，在项目根目录运行。请先核对表号，输出目录每次换新。

~~~sh
python scripts/main.py learn template.docx --cells 1:1 --name report --version v3 --library library
python scripts/main.py audit draft.docx --profile library/report/v3 --cells 1:1 --roles custom-t1-head --only cell_shading,cell_vertical_align --out before
python scripts/main.py apply draft.docx --profile library/report/v3 --cells 1:1 --roles custom-t1-head --only cell_shading,cell_vertical_align --require-coverage cell_shading,cell_vertical_align --strict --out after
~~~

`--cells 1:1` 指定第一张表有一行表头，`--roles custom-t1-head` 把修改限制在表头，`--only` 只放行两项属性。实测样例中，初稿表头格两项均未设置。初检列出 2 处差异，`after/formatted.docx` 中底色为 `DDEEFF`、垂直对齐为 `center`，回读 2 项均符合。只有表格样式或主题色时，请先确认能否读到明确值。

## 能改什么，如何确认已经查过

运行 `python scripts/main.py capabilities` 查看[属性清单和示例](references/coverage.md)。以下按工具的规则键计数，各项对应的 Word 功能大小不同。

| 范围 | 如何使用 |
| --- | --- |
| 21 项选区参数 | 用 `--focus` 定位 24 个 Word 属性入口，包括文字、段落、表格、单元格、行、节及样式校对 |
| 34 项可写样式 | 在字号、字体、缩进、行距等基础上，新增段落底纹、段落边框、制表位、单元格底纹、单元格边框、单元格垂直对齐。只改指定边，保留其他边和无关制表位 |
| 10 项页面参数 | 用 `--layout` 单独启用页面尺寸和边距等设置。先确认多节文档的对应关系 |
| 10 项只读设置 | 检查中文与西文、数字间距，对齐网格、右缩进调整、行首行尾禁则、西文换行、标点溢出和压缩，以及分节网格、镜像页边距。保留原值，不自动插入空格 |
| 7 类常规检查提示 | 标出突出显示、删除线、双删除线、隐藏、上下标、字符底纹和表格样式引用，交给用户判断 |

在 `coverage.json` 中，`measured_by_role` 记录实际比较过的属性，包括不符合项。`excluded_by_role` 记录范围外的属性。`unverified` 标明证据不足，`missing_required` 单列缺证据的必查项。旧模板库可继续用，要采集新增证据请从原模板学习到新版本目录。

**如何读“范围内通过”**　报告首页会提示部分属性未核验（`coverage.partial`）或旧模板缺少属性清单（`coverage.legacy`）。两种带提示的通过在严格模式下也返回 0。自动验收请读取 `warning_codes`，用 `--require-coverage` 指定不能漏查的属性。缺证据时 `--strict` 返回 2，批处理返回 3。建议先运行 `audit`，严格退出码不会撤销 `apply` 已生成的副本。

**一次长文档实测**　合成稿含 100 个段落、9 张表、13 个嵌入对象和 2 个节。指定章标题后，首轮处理 **20 个题注和 16 个引用**，第二、三轮均为 **0 处新增修改**。Word 导出的 PDF 中，16 个链接全部跳到对应题注所在页。

## 从你的排版任务开始

| 你手头的任务 | 可以怎么做 |
| --- | --- |
| 学校给了一份范文，要按它排论文 | 从 DOCX 或 DOTX 追溯样式继承，分别提取中英文摘要、关键词、各级标题、正文和参考文献等格式。样本相互矛盾时，保留分歧供你核对 |
| 导师只要求调整标题，其他地方已经定稿 | 指定段落类型和属性，单独调整字体、字号、粗体、行距、缩进或段前段后间距。可在映射中标出需要保护的前置段落 |
| 同一模板要反复用，还要区分不同年份 | 保存多个规则版本，比较新旧要求，按正式规范修订其中几项。可在 `evidence.json` 里追查每条规则的样本取值 |
| 每月都要交同一张报表 | 在正文、表格及普通页眉页脚填写 `{{月份}}` 等单行槽位。更正固定文字时，可要求匹配次数与预期一致。页眉中的复杂域和文本框保留 |
| 交稿前只想找问题 | 先做只读检查，按位置查看实际值、目标值和待复核项。需要看分页时，再逐页检查 PDF，或对比两台电脑导出的校样 |

**同一句话里只有几个词加粗，统一字号会怎样？** 如果这段文字字号一致、粗细混用，即使同时要求统一字号和粗细，常规排版也只调整字号，保留局部加粗并把粗细列为待复核。[查看混合格式与继承规则](references/styles.md)

## 从混排模板中选择代表段落

假设范文里有几段正文是 12 磅，另几段是 10.5 磅。直接照抄其中一段，可能把引文或表注的格式套进正文。可以按下面的顺序处理。

1. **找到差异来源。** 对模板运行 `inspect` 和 `learn`。在 `evidence.json` 的 `conflict_examples` 里，按段号找到冲突样本。加 `--preview` 可在本机看到短预览，清单应留在本地。
2. **只选有代表性的样本。** 在该模板自己的 `samples.json` 中保留摘要，设置如 `"roles": {"body": [4, 8, 10]}`，再用 `learn --samples` 生成新版本。其他角色继续正常学习。模板样本段号只决定学什么，修改范围由目标稿的映射和命令选项决定。
3. **保护前置页和段内格式。** 先在目标稿检查正文起点。报告题目、编制单位、日期中出现两类时可自动保护封面。只有一个字段、值另起一行或另有签名页时，手动设置 `protect_through`。只改正文字号用 `--roles body --only size_pt`，保留上下标及受保护的独立字符样式。
4. **检查引用并复查新稿。** 用目标稿的 `native-plan.json` 选择专项，加 `--require-bound-plan` 拒绝过期段号和表号。拆表或插入分节后，用新稿的映射和复查计划检查目标。最后在校样中验证页码、公式和引用落点。

[选样与文档绑定示例](references/portable.md) · [规则与版本](references/profiles.md) · [原生专项参数](references/native.md)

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

**封面、表格和字体一起查。** 对有填写线要求的封面使用 `--expect-cover-lines`，用可重复的 `--expect-font` 核对 PDF 实际字体名。例如在已安装依赖的 Python 环境中运行下列命令。请把文件和字体替换成自己的要求。

~~~sh
python scripts/main.py --batch scan proof.pdf --expect-cover-lines --expect-font SimSun --strict --out preflight
~~~

校样会提示部分图文遮挡、越界平行线和缺失字体。识别出可能的数字页码后，仍检查它上方是否只剩一两个字。字体名在全文出现不能证明每个字都用了该字体。导出公式前请先做 [LibreOffice Math 对照](references/portable.md#libreoffice-math)。[校样检查范围](references/proof.md)

已有 PDF 可直接检查。需要从可信文稿生成校样时，`render` 在 Windows 上调用桌面 Word，在临时副本中更新常用域、保存、重开并导出 PDF。**结构检查通过后，提交或打印前仍要在目标软件中核对分页和引用。**

### 在 Codex 里可以这样说

> 用 Word Format Skill 对照《论文模板.dotx》检查《初稿.docx》。先列出模板里相互矛盾的要求，再给我一份按段落定位的差异报告，暂时不要改稿。

> 只把一级标题的字号和加粗改成模板要求，保留正文、封面和页码。另存副本，告诉我哪些地方改了，哪些还要我确认。

> 比较同一份报告在办公室和家里导出的两份 PDF，列出分页、字体或文字位置发生变化的页码。

<details>
<summary>按任务查找全部 17 个命令</summary>

| 任务 | 命令 |
| --- | --- |
| 查看可写属性、只读设置和检测范围 | `capabilities` |
| 校验原生目录、图片、表格与资料来源 | `finish` |
| 识别段落、表格和分节，提取规则 | `inspect` · `learn` |
| 列出版本、修订规则、比较版本 | `list` · `revise` · `diff` |
| 只读检查、生成副本并复查 | `audit` · `apply` |
| 填写表单、插入可编辑公式 | `fill` · `math` |
| 用 Windows 桌面 Word 转换可信旧式 DOC、导出校样 | `convert` · `render` |
| 逐页检查、比较两份 PDF | `scan` · `compare` |
| 复核双文件交付、比较两个引擎 | `verify-pair` · `compat` |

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
- 常规模式的 `--strict` 在范围内通过时返回 0，其他结论返回 2。加 `--batch` 后，非通过结论返回 3，参数错误返回 2，运行错误返回 1。默认模式下返回 0 仍要看结论。
- 自动化工具可读取 `summary.json` 的可选 `warning_codes`。遇到 `mapping.uncertain` 请核对角色和前置页边界，遇到 `plan.unbound` 请核对专项计划的段号和表号。
- 完整报告和日志可能含原文、模板名称或路径。反馈请优先使用 `summary.json`，它只含版本、结论、计数及适用的固定风险代码。参见[本地反馈草稿](FEEDBACK.md)。

## 开发与分发

**Beta 4 独立验收**　Windows Python 3.11 通过 308 项，WSL Ubuntu 22.04 Python 3.12 通过 306 项，跳过 2 项需要 Office 公式转换样式表的测试。另测 60 条三级目录、跨 4 页的 80 行长表、空目录新建和回存后的目录读取。使用独立输出目录，三轮串接。

完整依赖安装后运行 `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`。测试采用合成文稿。桌面 Word 校样单独验证。发布准备见[构建与署名检查](RELEASE.md)，源码许可见 [MIT](LICENSE)。用户文档、字体、Office 资源和外部依赖未包含在源码包中。
