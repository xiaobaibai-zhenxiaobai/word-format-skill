# 原生 Word 专项配置

优先保留目标文稿 `inspect` 生成的 `native-plan.json` 摘要，把下面的 JSON 放在 `modules` 内。审核和写入均加 `--require-bound-plan`。参见[绑定与复查](portable.md)。

兼容旧版时，可将下面任一 JSON 对象保存为 UTF-8，交给命令行的 `--native`。只列出需要的模块。检查命令始终只读。要写入副本，运行 `apply`，添加 `--enable-native`，并在目标模块中设置 `"apply": true`。仅启用单一开关不会修改专项。实际排版和增删联动需要在 Word 中刷新域、重新分页并核对校样。

段号只统计 `word/document.xml` 中 `w:body` 的直属 `w:p`，含空段。表号独立统计直属 `w:tbl`，封面表也计入。节号、行号、列号、段号、表号均从 1 开始。先用 inspect 核对当前文档，再确定映射。下面示例的定位数字只为演示，切勿直接用于另一份稿件。保存为通用模板时，清除源稿专属的段号、区间和分页位置。

## 先决定每一项是检查还是写入 · Choose the scope

`inspect` 的 `guidance.json` 列出编号、分节、题注、公式、表格和文献的对象数与建议。`native-plan.json` 的 `modules` 初始为空。数量只用于定位。使用 `audit draft.docx --all-checks --strict --out review` 可以先做六项检查。打开 `scope.json` 的 `module_status`，核对 `not_selected`、`check_only`、`write_requested` 及实际改动。未适用或没有修改都不能单独说明符合要求。

例如，确认一级标题为 Chapter 1: Methods，那里有真正的表题和独立公式时，可仅把以下内容放入这份文档的 `modules`。若章标题已正确编号，单独评估是否需要选择编号模块。

~~~json
{
  "numbering":{"mode":"chapter","language":"en","suffix":":","apply":true},
  "captions":{"apply":true},
  "equations":{"apply":true}
}
~~~

~~~sh
python scripts/main.py audit draft.docx --map review-map.json --native native-plan.json --require-bound-plan --strict --out native-audit
python scripts/main.py apply draft.docx --map review-map.json --native native-plan.json --require-bound-plan --enable-native --strict --out edited
python scripts/main.py audit edited/formatted.docx --map edited/result-map.json --native edited/recheck-native.json --require-bound-plan --strict --out reviewed
~~~

先核实计划与授权，再逐行执行。示例的 `review-map.json` 是本稿已确认的角色映射。模板已保存时另加 `--profile` 指向具体版本。`--library` 和 `--rules` 用于建立或派生模板。标题与分节先处理，指定原文位置的文献操作先于其他引用改号，表格最后处理。拆表、分节和字符区间属于一次性坐标。输出检查计划关闭写入并去掉这些旧坐标。

When creating a new chapter list with dependent numbering, the colon or period may move into a leading title run. This keeps the visible punctuation while preventing Writer from including it in the number. Check both the title and the displayed cross-references. Existing lists and fields stay in place. Select each module separately. Confirm input positions before editing, then use only the output-bound files for a fresh audit.

## 多级标题

```json
{"numbering":{"apply":true,"mode":"decimal","include_unnumbered":false,"bind_heading":false}}
```

- 模式 `decimal` 显示 1、1.1、1.1.1，`chapter` 的一级改成第1章。转换必须选定模式。检查时可省略模式，按手打前缀推断。
- 章式编号默认生成中文“第…章”。外文章号显式指定 `{"numbering":{"mode":"chapter","language":"en","suffix":":","apply":true}}`。en、de、fr、es、it 依次对应 Chapter、Kapitel、Chapitre、Capítulo、Capitolo。suffix 允许冒号、句点或空串，默认空串。前缀、阿拉伯数字和标题之间需要空白。先核实 h1 至 h9 的映射。列表从 1 开始，跳号可能被重排。
- `include_unnumbered` 不会将常见罗马数字、附录或与目标语言不匹配的章号当成无编号标题。数量、单位和外文标题只做有限识别，请核实原文。
- 支持 Table、Tabelle、Tableau 等章内题注及 Eq. (1.2) 等公式引用。拆表可随原题生成 Table 1.2 (continued) 等续表标签。转换前确认采用按章计数，全篇连续题号不应直接套用。已有公式号保留半角或全角括号。
- `{"bibliography":{"style":"numeric"}}` 仅核对方括号数字条目、重复项、首引顺序与原生关联，跳过文种标志和标点，不可与 ascii 或 punctuation 写入合用。仍需人工核实具体引文规范。原生引文转换会设置上标，作者年份制、普通行内编号请关闭该写入。
- 对已明确为 h1 至 h9 的连续层级建立九级原生列表，保留现有样式，写入段落大纲级别。纯数字开头可能是列表或版本号，先用映射确认角色。遇到缺父级、复杂域、疑似金额或已有自动编号，保留既有体系并报告。首个 back 标题结束正文标题编号。
- `include_unnumbered` 允许明确分级且无手打号的普通标题参与编号。`bind_heading` 将标题绑定至 Word 内置 Heading 1 至 9，可能改变继承样式。需要 STYLEREF 联动且未使用内置标题时可明确启用。编号符号继承段落字形。
- 检查涉及 `word/numbering.xml` 的抽象列表与实例、`word/styles.xml` 的样式继承、段落的 `w:numPr` 和 `w:outlineLvl`。实际显示的列表起点、重启和跨章节结果须复核。

## 分节、页眉页脚和注释

```json
{
  "sections":{
    "apply":true,
    "break_before":[7],
    "sections":{
      "1":{"page_format":"upperRoman","start":1},
      "2":{"header":"{chapter}","footer_page":true,"page_format":"decimal","start":1,
           "orientation":"portrait","size_cm":[21,29.7],"margins_cm":{"left":3,"right":2.5}},
      "3":{"start":null,"orientation":"landscape"}
    },
    "notes":{"font_pt":9,"east_asia":"宋体","latin":"Times New Roman"}
  }
}
```

- `break_before` 在选中顶层段落前插入下一页分节。节号按拆分后顺序计算。检查原稿时不猜测新节号，输出副本应重新检查。已有首页不同、连续节、奇偶节等特殊分节须单独处理。留意分节段对前一页的影响。
- 每节只设置列明属性。`size_cm` 为纸张宽高，方向可选 portrait、landscape。边距可选 left、right、top、bottom、header、footer、gutter，单位为厘米。`page_format` 支持 decimal、upperRoman、lowerRoman、upperLetter、lowerLetter、chineseCounting。`start` 指定起始页码，null 表示续前节。
- `header` 是手工确认的单行文字，或 `{chapter}` 取本节唯一的 h1。原生编号标题需内置 Heading 1 方可自动提取章号。`footer_page:true` 写入 PAGE 域。已启用奇偶不同或首页不同时可分别指定 `even_header`、`first_header`、`even_footer_page`、`first_footer_page`。不会自动启用全局奇偶开关。新页眉页脚为居中的单段，复杂页眉页脚保留。默认保留下一节继承的旧内容，必要时显式重连。
- `notes` 是脚注、尾注普通文本的字号和字体，按键选用。跳过标号、分隔线和复杂域。页眉、页脚与注释使用独立部件及关系。

## 图表题注与公式

```json
{
  "captions":{"apply":true,"separator":"-","move":[12],"targets":{"8:图1-3":12}},
  "equations":{"apply":true,"separator":".","unwrap_display":false,
               "number_unlabelled":false,"targets":{"16:式（1.4）":17}}
}
```

- `separator` 选择章号与序号之间的 `-` 或 `.`。需要可识别手打章号，或带原生列表的内置一级标题。章内按图、表、公式分别计数。手打章号采用静态章号和分章 SEQ，内置标题自动编号采用 STYLEREF 和章内 SEQ。手动章号变化后需重新核实。
- `figure`、`table` 标记题注段，支持图、表、Figure、Fig.、Table。识别相邻对象并检查图下表上，仅 `move` 中明确允许的简单相邻对象可重排。复杂锚点、分节和保护结构保持原状。普通正文中的“图 4 为……”和“Table 1 shows …”优先作为说明句。明确的段落映射优先。单号如“见图 4”“See Table 1”与章内号如“见图 1-4”分别匹配。支持“式（8）”“公式（1-2）”等带括号的引用。转换依据同类、同原号的唯一目标。没有匹配时保留文字。重跑后的新编号即使恰好相同，也不自动绑定旧的手打引用，请核实后用 `targets` 指定。
- `equation` 标记独立原生 OMML 公式。保留数学树，按本节可用宽度设置中央、右侧制表位，编号采用全角括号。仅明确选定 `number_unlabelled` 时给无号公式编号。`unwrap_display` 可移除只有一道公式的简单显示外壳，可能改变行内字形。多栏、矩阵对齐块、跨行式、图片和 OLE 公式需复核。长式是否撞号必须看校样。
- “表 1–3”“Tables 1–3”和“式（1）至（3）”这类省略或范围写法可能有多个目标。保留待确认的两端并提示复核。同段其他能明确定位的提及仍可绑定。两端已有相符的 REF 时继续核对域值。单数形式的“表 1-3”按章内号识别，若原意是范围，请先明确各项对应关系。
- 正文提及通过 `REF 书签名 \h` 指向对应编号。存在重号时，可用 `targets` 按“原段号:原提及”关联目标原段号。同一段同一原文只选一个目标。日期、金额、单位和歧义语境保留。存在旧序列、受保护对象时可能整组跳过。

### 章号、标点和重新计数 · Chapter labels and restarts

新建的图、表、公式各用独立的章内 SEQ 序列。两章各两张表，正常应为 1-1、1-2、2-1、2-2。普通自动标题通过数字型 STYLEREF 取得章号。手打章号保留固定数字。跨章复制或移动对象不会自动更换其 SEQ 名称，请重新核对各章计数和引用。已有自动域保持原状。

Writer 24.2 的实测样本中，自动标题 `Chapter 1: Methods` 的冒号可能进入编号，出现 `1:-1`。若需保留标题标点且用户接受固定数字前缀，可以在创建新题注和公式号前，确认每个一级标题的原始段号和章号。以下仅展示本稿绑定计划里的 `modules` 内容。示例中第 1 段和第 8 段恰好是前两章的一级标题。

~~~json
{
  "numbering": {"apply": true, "mode": "chapter", "language": "en", "suffix": ":"},
  "captions": {"apply": true, "fixed_chapters": {"1": 1, "8": 2}},
  "equations": {"apply": true, "fixed_chapters": {"1": 1, "8": 2}}
}
~~~

用 `inspect` 生成本稿的 `native-plan.json`，保留外层 `source_sha256`。只启用用户授权的模块。已经有自动一级标题时省略 `numbering`。使用 `apply --native PLAN --enable-native --require-bound-plan` 写到新目录。章号须与本次识别的从 1 起的顺序相符。无对应一级标题、过期计划或不一致的确认值会被拒绝。不能存入通用模板。只对指定模块和章节固定数字前缀，章内序号和 REF 引用仍为域。更换章序后复核。若旧稿已经带有错误编号域，保留该稿，回到转换前的副本或在目标编辑器中人工核对。

New figures, tables and equations use separate SEQ counters in each chapter. Expect 1-1, 1-2, 2-1, 2-2 across two chapters. Verify numbering after moving items between chapters because the SEQ names stay with the items. Typed chapter labels have a literal prefix. Existing fields are preserved.

Writer 24.2 may import the colon in a heading such as `Chapter 1: Methods` into the number, resulting in `1:-1`. With explicit approval, set literal chapter prefixes for the specified modules and headings only. The example shows the `modules` portion of a plan where paragraphs 1 and 8 are the first two numbered headings. Use the original paragraph numbers and keep the current document digest from `inspect`. Omit `numbering` for existing automatic headings. Use `--require-bound-plan`. Values must match the recognized one-based chapter order. Never store these confirmations in a reusable profile. SEQ and REF fields remain live. Review after any chapter changes. For an older converted document, keep the original and work from a pre-conversion copy or check existing fields in the editor.

## 表格

### 只调整重复表头或禁止拆行

```json
{
  "tables":{
    "apply":true,
    "mode":"flags",
    "tables":{"1":{"headers":2},"3":{"cant_split":true},"4":{"headers":1,"cant_split":false}}
  }
}
```

只处理指定表的直属行。只写 `headers` 就只调整 `w:tblHeader`，0 表示取消重复。只写 `cant_split` 就只调整 `w:cantSplit`，false 允许拆行。保留原有边框、列宽、字体、对齐、数据和内嵌表。可处理合并单元格，纵向合并跨表头边界时拒绝重复表头。浮动表、受保护、修订或不规则行结构需另行核实。检查针对直接行属性，实际分页、样式继承和超高行需复核。空配置 `{"tables":{}}` 仅盘点。

### 三线表与有依据的续表

```json
{
  "tables":{
    "apply":true,
    "mode":"three_line",
    "tables":{
      "2":{"headers":1,"width_cm":15,"widths":[2,4,3],"decimal":[3],"right":[1],
           "outer_pt":1.5,"inner_pt":0.75,"font_pt":10,"split_before":[21,44]},
      "3":{"headers":2,"word_breaks":[18,40,62],"reserve_rows":2,"continuation":"续表2-1"}
    }
  }
}
```

- 仅适用于显式选择的简单矩形数据表。默认要求位于已识别的正文区域。无一级标题的商业报告需逐表确认后在表内指定 `allow_unmarked:true`。跳过合并、嵌套、含域或保护结构的表格。
- 三线表会调整边框、列宽、段落、单元格边距、重复表头和行拆分。默认外线 1.5 磅、内线 0.75 磅，继承原字号，宽度限制在当前页文字区。`widths` 按列宽比例指定。省略 decimal 和 right 时识别数值列，空数组可关闭自动识别。列宽不足时退回右对齐并提示。
- `split_before` 是确认过的原表续段首行。`word_breaks` 是当前稿件在 Word 实测的后续页首行号，按均匀行高估算分段，`reserve_rows` 用于标题预留。两者互斥。省略时不拆表。可指定以“续表”开头的 `continuation`。续表需逐页重新分页核对。副本复检会重算拆分后的表号，去除一次性拆表指令。

## 参考文献与原生引文

```json
{
  "bibliography":{
    "apply":true,"ascii":true,"punctuation":true,"native":true,"order":"first",
    "paragraphs":[11,15],"spans":{"22":[[5,8,"[2]"]]},"exclude_spans":{"11":[[3,6,"[1]"]]}
  }
}
```

- 识别参考文献、主要参考文献、参考资料、References、Bibliography、Works Cited 等标题下的单段数字型书目。按文献类型提示可能缺少的字段、重复条目、首引顺序和缺引。只检查形态，来源真实性、论据支撑和其他引注体例需人工核实。
- `ascii` 规范可确定的著录分隔符，`punctuation` 处理末句点。保护标题内标点、日期和网址，复杂条目保留。
- `native` 将明确选中的数字引文转换为原生自动编号、书签、上标和 `REF 书签名 \n \h \* CHARFORMAT`。可在 Word 中刷新域后测试 Ctrl+单击。连续区间展开为多个独立引文。`order` 可选 keep 保留顺序，或 first 按首次引用重排。
- `paragraphs` 指明完整引文段。`spans` 对另一组段落精确授权，区间为可见 `w:t` 拼接文本中从 0 开始的左闭右开字符位置及原引文。`exclude_spans` 排除已确认的非引文。英文姓名后紧接序号可能像数组下标，需精确选区。条目与引文必须覆盖完整。含文献插件、修订、旧域或重排后可能失效的手打号时保留并提示。
- 复查核对本工具生成的 Bib_ 书签、缓存值、上标、编号和跳转开关。请在副本中增删条目再刷新域测试联动。

## 多专项联动

1. 同一次写入依次处理标题编号、分节、文献、题注、公式和表格。精确引文选区按输入文档的可见文字位置给出。文献选区在题注及公式引用改号前处理。例如把“表1-10”改为“表1-1”时，后面的引文仍使用原稿位置。跨段复杂域涉及的正文提及会保留并提示复核，明确指定却无法安全定位的目标会停止执行。
2. 自定义章标题转自动编号后，章页眉、题注或公式可能无法提取章号。若同一任务需要这些联动，请保留手打章号，或在接受标题样式变化后明确设置 `bind_heading:true`。程序不会替用户确认样式更换。已有祖先样式列表的标题和文献条目受保护。
3. 三线表重建完成后，单元格样式会重新定位到当前表格。如果单元格规则破坏已验证的三线表要求，例如把居中表头改为右对齐，操作会停止。若拆表影响 `--cells` 的表号或范围，请先拆表，再重新识别和指定单元格。单独执行三线表专项仍可生成续表及复查计划。
4. 使用 `result-map.json` 和 `recheck-native.json` 对交付副本执行 audit。结构核验不能替代 Word 中的域刷新、校样检查和增删联动测试。

## 程序接口

`wordskill.native.validate(options)` 检查键和类型，定位范围需在实际文档中核对。`run(parts,root,rows,options,apply=False)` 返回逐项记录，写模式原地修改 XML 和其他部件。仅在调用完整成功时序列化主文档并另存副本。异常时丢弃内存改动，重新从原包读取。`recheck(options,changes)` 为输出副本生成只读计划，移除原稿专有限定并重映射拆表后的表号。

结构检查不能确认 Word、WPS 和其他阅读器中的真实分页。记录中的“已修复”对应已写入的属性或结构，其他未实测项目需分别验收。
