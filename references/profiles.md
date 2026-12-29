# 模板、映射和验收范围

混排成品可以用 `learn --samples` 选定代表段落。见[样本和冲突处理](portable.md)。

## 候选映射与样本

先看 `guidance.json` 的 `body_samples`、`warnings`、`review_ids` 和 `suggestion`。只有结构连续的编号标题才可能生成 `suggested-map.json`。检查数字列表是否被误选，核对 `protect_through` 是否恰好覆盖前置页，再把核实的文件交给 `--map`。`body_sample_missing` 提醒找不到普通正文例段，`body_rules_missing` 表示模板未学到可用正文规则。仅用确认过的样本运行 `learn --samples`。代码线索和显著字号差异会收紧学习与写入的范围。普通局部加粗不会自动禁止调整整个段落。

## 角色如何确定

把学校的提交说明、正式样式文件和示范稿放在项目的私有目录。先检查它们是否属于同一版。文档类别 thesis、course、paper、business 和 generic 是检索信息，不会触发任何学校的默认规则。

inspect 针对正文顶层段落给出编号、推测的角色、样式名、属性和来源。段号包含空段，表格另计。默认保护目录项、独立图片、部分封面线索、代码、普通列表、附录中的不明确段落。无法保证辨认全部封面，遇到签字页、评分页、特别表单或多语言文件先检查映射。封面包括的表格仍独立编号，不为其启用表格专项即可。必要时加 `--map path/to/map.json`。

```json
{
  "protect_through": 6,
  "paragraphs": {"7":"title","8":"h1","9":"body","12":"skip"},
  "styles": {"方法标题":"h2","客户提示":"custom-callout"}
}
```

建议在 inspect 生成的 map.json 里补充这些键，保留 source_sha256。明确的前置段保护优先，之后依次使用指定段号、已出现的样式名、结构和文本线索。skip 可排除普通样式写入，不能替代原生模块自己的授权范围。跨段落重新排序或拆分表格后重新 inspect。映射仅用于单个源文件，不写进共享规则。

可用角色包括 h1 至 h9、title、body、zh-title、zh、zh-keywords、en-title、en、en-keywords、toc-title、toc、table、figure、equation、inline、image、back、ref、source、skip。图题用 figure，表题用 table，后置标题用 back。自定义角色使用 custom- 前缀，例如 custom-summary。toc、image 和 skip 不直接套普通样式。数字标题可通过真正的大纲级别或人工映射确认。遇到“1.2 版本更新”不会直接转成列表。

## 表格和页面

`--cells 1:1,3:2` 会按物理表号，学习或处理第一张表的首行和其余各行、第三张表的前两行和其余各行。对应 custom-t1-head、custom-t1-body、custom-t3-head、custom-t3-body。目标稿须再次指定范围。跨表复用前确认表号、表头和结构一致。仅学习单元格的普通段落与文字，不推断表格条件样式、纵向合并语义和所有边框。嵌套表不允许整表批量操作。

每节读取显式宽高、方向、上/下/左/右边距、页眉页脚距离和装订线。pages 用毫米，可只指定关心的维度。负边距等非常规情况留待人工处理。节序不一致时先用 sections 处理分界，再对新稿检查。页面规则写入用 --layout，多节同时加 --match-sections。不要让页面规则和分节计划对同一几何属性给出不同值。

inspection.json 的 structure 与 evidence.json 的 _structure 记录显式页码、分栏、首页不同、页眉页脚关系类型、表格网格、表头与禁止拆行计数、公式数量和部分常见域的计数。这里不会复制页眉内容。learn 加 --capture-structure 会采纳其中的 suggested_native 作为只读检查，覆盖已明确设置的受支持页码规则、连续表头、整表禁止拆行。原生写入另按 [专项说明](native.md) 明确授权。动态页眉、复杂编号和引用目标仍需制定方案。

## 从正式细则修订

模板版本目录包含三个文件。profile.json 保存规则、源摘要、冲突和补丁历史。evidence.json 保存每项属性在不同样本的取值分布。manifest.json 用 SHA-256 检查两份文件的意外改动，不能证明作者身份。移动时复制整个版本目录。版本名必须唯一，绝不就地覆盖。归档首选组织、文档名、专业、学期和版次的组合。

补丁可用于 learn 或 revise。这个例子只作演示，不能视作任何学校的正式细则。

```json
{
  "roles": {
    "h1": {"font_east_asia":"黑体","size_pt":16,"bold":true,"align":"center"},
    "body": {"font_east_asia":"宋体","size_pt":12,"line_multiple":null,"line_rule":"exact","line_pt":20,"first_line_pt":null,"first_line_chars":2}
  },
  "required": ["h1","body"],
  "pages": {"all":{"left_mm":30,"right_mm":25}},
  "note": "演示参数。实际使用时填写细则版本和条款位置"
}
```

- 同角色属性逐键合并，null 删除一项约束。角色值为 null 删除该角色的规则。切换磅和字符、倍数和固定行距时删除另一单位。
- required、pages、native 一旦给出即整体替换。pages 可用 all 或从 1 起的连续节号。required 只检查角色出现与否。不要把特定客户的引文选区、真实姓名、页眉文字或临时表号发布到公共库。
- 角色内不同样本有差异或有的未设置时跳过该属性，保留分布。单一样本仅证明该段落的设置。样本没有明示的属性不代表关闭。规则冲突出现于目标角色时报告待复核。用补丁显式确定取值或移除约束。标识符相同的样式不保证两份文档继承相同。
- 缺少正式模板时，可以使用自行创建的最小 DOCX 做样本，依据正式说明补充参数。详细字体、缩进和混排边界见 [styles.md](styles.md)。

## 输出约定

### 冲突与局部检查

- 行距模式有分歧时，相同的磅数也只保留在证据中。旧版规则库在读取时同样排除这类孤立数值，磁盘上的原版本不变。补丁应同时给出模式和数值。用 `diff` 可查看 `conflicts/角色/属性` 的变化，包括显式移除冲突约束。
- 同时写入页面与原生分节参数时，先换算为 Word 的 twip 比较。如果同一节同一属性的目标不同，操作终止。新增分节与页面写入须分次执行。高公式同时启用公式专项写入和固定行距模板时，也会停止并提示核对。
- `--roles` 选择的每个角色都必须在筛选后留有规则。只用 `--only` 时，每个指定属性都要有可检查对象。显式选定角色时还要分别检查各角色保留的属性。缺少实测会影响严格模式退出码。所选属性按各角色已有规则取交集，未要求每个角色都定义所有属性。
- 仅盘点表格且未选择单元格或具体表格规则时，整稿报告会标记表格未实测。只有“已修复”操作记录，没有最终通过项时，结论为证据不足。

audit 不生成改稿。apply 输出 formatted.docx、scope.json、report.json 和 report.html。修改原生结构后还输出 result-map.json 与 recheck-native.json，供新副本核验。fill 与 math 输出 filled.docx。独立的校样和兼容性命令见 [proof.md](proof.md)。

报告区分不符合、待复核、未实测、未适用、已修复、通过。verdict 从最终复查项判定，出现不符合优先为未通过，存在待复核为需复核，缺实测或无有效检查为证据不足。范围内通过只对选择的属性和模块有效。--only 或 --roles 会缩小范围，不用于全稿认证。原生结构中不确定的序列和疑似错误会保留待复核。scope.json、报告、Word、PDF 与映射均属于用户项目资料，可能含文档片段，勿直接公开。
