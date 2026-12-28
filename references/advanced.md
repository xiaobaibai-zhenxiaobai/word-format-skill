# 字符边框、自动段距、行号、分节与校对 · Six more selection controls

同一份实验记录里，只给批次标签加框，保留周围的文字。指定一段使用自动段前和段后间距，跳过该段行号。最后一节内容垂直居中。只为批次代码使用的自定义样式关闭拼写与语法检查。

The sample puts a border around a batch label, enables automatic spacing on both sides of one paragraph, skips its line number, centers the final section vertically and excludes a single custom code style from proofing.

## 先看完整示例 · Rehearse the workflow

在技能目录中使用安装了依赖的 Python。每次选择全新的输出目录。以下命令生成三个合成稿，执行三轮修改与复查，再用反向规则检查能否复原设置。三轮预期改动为 6、0、0，复原改动为 6。比较控制值、正文与受影响的文档部件。恢复到明确的关闭值时，原文件中缺省的属性可能变成显式值。

Run from the installed skill with a fresh output path. Expect six changes, then two passes with zero changes and an explicit reset of all six. A reset may write explicit defaults. The original file stays intact.

~~~sh
python tools/check_extended.py --out trial-structure
~~~

校样时使用完整依赖，选择本机可用的一条命令。只对本地生成的可信示例启用渲染。核对 `rounds.json` 和每轮校样。返回 2 时要查看报告，不得将已有校样视为通过。

With the full dependencies, choose the command for your local renderer. Render only the trusted local example. Review `rounds.json` and each proof. Exit 2 means findings remain.

演示稿有意保留短页并关闭批次代码样式的校对，因此有校样时预期返回 2。Word 检查样式提示，Writer 还需核对分节对齐与行号。结构测试预期返回 0。

Expect exit 2 on rendered examples. The sample has short pages and uses a custom style that disables proofing. Check the style in Word. Also verify vertical alignment and line numbering in Writer. The structure-only trial should exit 0.

~~~sh
python tools/check_extended.py --renderer word --trusted --out trial-word
python tools/check_extended.py --renderer libreoffice --trusted --out trial-writer
~~~

## 如何选择 · Targets

`focus-map.json` 由本次 `inspect` 生成，保留 `source_sha256`。下面只展示其中的 `targets`。真实稿要重新定位，不能套用示例中的段号。按[选区操作](focus.md)分别检查样本和稿件。

Use the digest from each document's own `inspect` result. Only the `targets` object is shown here. Locate the real paragraphs in the current file and follow the [selection workflow](focus.md).

~~~json
{
  "label": {"paragraph": 2, "start": 7, "end": 18},
  "observation": {"paragraph_format": 4},
  "decision": {"section": 2},
  "identifier": {"style_id": "LocalCode", "confirm_paragraphs": [6]}
}
~~~

- `paragraph` 用于文字，`paragraph_format` 用于整段。正文顶层段落与节从 1 开始。文字按 Unicode 码点计数，起点从 0 开始，终点不包含在内。每个位置各用一个名字。
- 初查样式时先省略 `confirm_paragraphs`，运行 `inspect FILE --focus MAP --out REVIEW`。核对 `inspection.json` 中 `focus.evidence.identifier.affected_paragraphs` 的全部实际段落。仅在授权更改该样式及其所有使用处后，按从小到大写入确切段号。修改样式还会影响今后使用该样式的新内容。
- Use `paragraph` for text and `paragraph_format` for the whole paragraph. Top-level body paragraphs and sections are one-based. Text offsets count Unicode code points from zero with an exclusive end.
- Omit `confirm_paragraphs` for the initial inspection. Check every actual use under `focus.evidence.identifier.affected_paragraphs` in `inspection.json`. To change a style, obtain authorization for the style and all its uses and supply the exact sorted list. Future uses of that style will inherit the setting too.

## 可以写什么 · Allowed values

以下是 `learn FILE --rules RULES` 使用的独立规则文件。也可以直接从样本文档的选区学习。只需部分属性时，用 `--only` 和 `--require-coverage` 指定相同的必查键。

Supply this file to `learn FILE --rules RULES` or learn from explicit selections in the template. For a narrower job, pass the same required keys to `--only` and `--require-coverage`.

~~~json
{
  "focus": {
    "label": {"text_border": {"style": "single", "color": "127B62", "width_pt": 1, "space_pt": 1}},
    "observation": {"before_auto": true, "after_auto": true, "suppress_line_numbers": true},
    "decision": {"page_vertical_align": "center"},
    "identifier": {"style_no_proof": true}
  }
}
~~~

| 规则 / Rule | 作用与限制 / Scope and limits |
| --- | --- |
| `text_border` | 仅普通字符单实线，颜色为六位 RGB。`width_pt` 可取 0.5、0.75、1、1.5、2.25、3、4.5、6，`space_pt` 为 0 到 31 的整数。用 `"none"` 取消。Single solid run border only. Review mixed, theme or patterned borders. |
| `before_auto`, `after_auto` | 两个独立布尔值。保留原有手动数值和行距。Automatic spacing is renderer-dependent. Existing manual spacing values remain in place. |
| `suppress_line_numbers` | 布尔值。要求所在节已有可识别的行编号。跳过段落不会自动给文档开启行号。Skip a paragraph in an already numbered section. |
| `page_vertical_align` | `top`、`center` 或 `bottom`。针对完整节，复查连续分节、分栏与文字方向。Use one full section. Check all of its pages and the next section. |
| `style_no_proof` | 布尔值。仅独立、自定义、全部使用处可确认的段落或字符样式。受保护、继承、链接、隐藏使用或直接覆盖需复核。An independent custom character or paragraph style with fully known usage is required. |

不要为让检查通过而移除批注、书签或保护。检查 `coverage.json` 中的 `missing_required` 与 `unverified`。重新保存后请用新选区文件。请在目标软件检查段距、行号和分节页面。用软件的校对设置确认是否跳过拼写检查，PDF 无法证明这一项。

Keep bookmarks, comments and protections intact. Review `missing_required` and `unverified` in `coverage.json`. Use the updated selection after saving. Verify spacing, line numbers and section pages in the target application. Check spelling behavior there as well. A PDF cannot demonstrate the proofing setting.
