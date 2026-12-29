# Linux 与跨平台工作流 · Cross-platform workflows

[中文首页](../README.md) · [English guide](../README.en.md)

On Linux, `python scripts/main.py --check-env --uno-python /usr/bin/python3` tests the selected interpreter without opening Writer. Use the matching trusted Python path. Check `uno_bridge` even when the default core probe returns 0. Only a real export can confirm rendering.

Linux 上可用 `--check-env --uno-python /usr/bin/python3` 实测指定解释器能否加载 UNO。根据安装位置替换为可信的绝对路径。默认自检退出 0 时仍需查看 `uno_bridge`。

## 中文操作

先在项目目录使用虚拟环境。下列命令中的 `python` 指安装了项目依赖的解释器。Ubuntu 可用 `python3 -m venv .venv` 和 `.venv/bin/python -m pip install -r requirements-full.txt`。不要向受系统管理的 Python 强行安装。安装到全新目录，保留原稿。所有输出目录和模板版本都需要新建。

### 先确认环境

单独运行 `python scripts/main.py --check-env`。即使没有安装 lxml 也可以查看结果。退出码 0 表示基础依赖可用，缺失则返回 1。检查 `pdf`、`examples`、`office_xsl` 等具体字段。注册信息和文件检查不能证明 Word 可以启动。

### 从混排成品中学习

~~~sh
python scripts/main.py inspect sample.docx --preview --out source-index
python scripts/main.py learn sample.docx --name example --version v1 --library library
~~~

1. 查看 `library/example/v1/evidence.json` 内目标角色的 `attributes` 取值和计数。新模板的 `conflict_examples` 为每个冲突值列出最多五个样本位置。缺失值或不一致的属性仍不自动采用。
2. 结合 `source-index/inspection.json` 确认样本。加 `--preview` 会在本地记录前 64 个字符，包括段落、表格首行、页眉页脚。清单只能私下使用。
3. 保留 `source-index/samples.json` 中原有的 `source_sha256`，把 `roles` 改成诸如 `{"body":[4,8,10]}` 的对象。段号须指向同一模板中已确认的正文段落。只对列出的角色缩小学习范围。其他角色仍按原方式学习。若角色本身有误，先修正 `map.json` 并在学习时传入 `--map`。
4. 选择样本不能限制目标稿的改动段落。将目标稿中不应统一字号的代码段等在该稿的 `map.json` 中单独标为 `skip`。若正式规范有明确数值，也可直接用 `revise --rules` 确认。

~~~sh
python scripts/main.py learn sample.docx --samples source-index/samples.json --name example --version v2 --library library
python scripts/main.py inspect draft.docx --preview --out draft-index
python scripts/main.py audit draft.docx --map draft-index/map.json --profile library/example/v2 --roles body --only size_pt --out audit-size
python scripts/main.py apply draft.docx --map draft-index/map.json --profile library/example/v2 --roles body --only size_pt --out new-size
~~~

### 专项定位与题注

无章商务稿开头十个顶层段落内，报告题目、编制单位和日期三类字段中有两类即可触发保护。第三类出现时，保护范围随之延伸。重复日期只算一类。支持“报告名称”“编制部门”“编制日期”和英文 Report Title、Prepared by、Date。请使用单独的字段名或带冒号的字段。只有一类字段、值另起一段，或后面还有署名、密级时，请先核对正文起点并设置 `protect_through`。

当边界不明确时，报告会列出待确认段的实际角色。若显示 `body`，该段可能已按正文规则处理，请对照变更记录。命令行、双语 JSON、HTML 和 `summary.json` 共用风险代码。JSON 的顶层 `warning_codes` 仅在有相应提示时出现。角色或前置页边界待确认用 `mapping.uncertain`，专项计划未绑定用 `plan.unbound`。自动化流程还应检查 verdict 和 checks。需要拒绝未绑定计划时加 `--require-bound-plan`。

先看目标稿的 `inspect` 结果。开头集中出现学生身份、课程等字段时，工具会查找后续的首章或摘要，并保护其前的段落。若正文起点不明确，可能保留更多内容并提示复核。请在本稿的 `map.json` 里标明首章为 `h1`，或设置 `"protect_through": 8` 保护前八个正文顶层段落。这个数字仅为示例，表格和单元格不参与计数。显式保护优先于段号映射。表格专项和指定单元格仍需单独核实授权范围。

已确认的一级标题可以使用 `1. Scope`、`1． 方法`、`1.项目说明`。普通手打列表不会仅凭点号获得章号。用 `captions` 或 `equations` 可保留手打章号并生成域。只有明确启用 `numbering` 时才按所选模式重建标题列表。`decimal` 的一级显示为 1，原来的尾点不会保留。

从目标稿的 `draft-index/native-plan.json` 开始。保留摘要，仅编辑 `modules`。例如把它设为 `{"captions":{"separator":"-"}}`。手打的“图3-1”需要明确的第三章。若“三、方法”确为该章标题，先把该段在目标稿的 `map.json` 中标为 `h1`。正文列表不要映射成章标题。已有 Word 列表、跨章重号、分组不明仍须核实。

~~~sh
python scripts/main.py audit draft.docx --map draft-index/map.json --native draft-index/native-plan.json --require-bound-plan --out audit-native
~~~

审核后，仅在拟写入的模块内加 `"apply":true`。再执行下列步骤。

~~~sh
python scripts/main.py apply draft.docx --map draft-index/map.json --native draft-index/native-plan.json --require-bound-plan --enable-native --out new-native
python scripts/main.py audit new-native/formatted.docx --map new-native/result-map.json --native new-native/recheck-native.json --require-bound-plan --out recheck
~~~

建议始终使用 `--require-bound-plan`。如另带模板，此选项还要求外部计划显式覆盖模板中全部专项。映射文件的摘要只约束映射，无法代替专项计划的摘要。

| 传给 `--native` 的 JSON | 默认 | 加 `--require-bound-plan` |
| --- | --- | --- |
| 旧式扁平计划 `{"captions":{}}` | 兼容读取，无段号漂移保护 | 拒绝 |
| 新版外层 `{"modules":{"captions":{}}}` 缺少 `source_sha256`，或摘要为空 | 拒绝 | 拒绝 |
| `inspect` 生成的 `native-plan.json`，包含 `modules` 和当前文档摘要 | 接受 | 接受，需满足上述覆盖条件 |
| 有摘要但文档已变化 | 拒绝 | 拒绝 |

文件名不会决定格式。旧式扁平计划只有在专项选项本身有效时才可用，写入仍需两层授权。不要删除外层或手改摘要绕过拒绝。先对当前输入重新 `inspect`，再核实各模块作用位置。只读 `audit` 不会新建公式书签，授权 `apply` 后应检查输出副本中的域和引用。

### 页眉页脚

- 普通单行槽位使用 `fill draft.docx --parts header,footer --values values.json --out new-parts`。例如 `values.json` 为 `{"course":"统计学"}`，对应 `{{course}}`。不写 `--parts` 时仍只填写正文和表格。
- 对已人工核实的错字，可用 `fill draft.docx --parts header --literal --expected-count 2 --values fix.json --out repaired`。例如 `fix.json` 为 `{"示例学远":"示例学院"}`。一次只允许一对明确的原文和新值。共享部件按 XML 内实际出现次数计数，与页数无关。数量不符时不交付。
- 范围为分节引用的标准页眉页脚部件，可能包含首页、偶数页等变体。复杂域、控件、文本框、书签等复杂段落不予替换。工具不会判断校名是否正确，也不会自动全篇纠错。

### 公式、校样与批处理

只改字号时，普通文字和可处理的强调文字按规则修改，上下标、域和受保护的独立字符样式保留。严格模式以最终结论为准，待复核、未通过和证据不足都会返回非零。未实测项也可能使检查无法通过。

即使 DOCX 中存在原生公式，缺少 LibreOffice Math 也可能导致 PDF 公式区空白。请查看文末的[导出对照](#libreoffice-math)。首次在目标机器交付前，先做对照，再目视检查实际输出。

- `math draft.docx --slot "{{eq}}" --formula examples/fraction.mml --math-engine portable --out new-math` 可在 Linux 导入基础 MathML。支持普通行、标识符、数字、运算符、文本、分式、根式和上下标。带修饰属性、矩阵、积分排版和 LaTeX 请用合适的完整转换方式。默认仍使用本机 Office 样式表，绝不打包 Office 组件。插入结果须复核数学语义。
- `scan proof.pdf --expect-cover-lines --out visual` 用于明确要求填写线的封面。扫描默认会检查前两页是否分布有多组不同的常用中英文封面标签，以及第一页多条长线、第二页未见长线的异常。可选开关额外检查已识别标签附近的长横线，不足以定位标签时返回未实测。无文字层、特殊字距、表格边框、旋转或刻意分开的封面都可能影响判断。PDF 无法证明源 DOCX 下划线属性丢失。
- Linux 可检查由其他软件独立导出的 PDF。Word 重开、更新域和导出仍需 Windows 桌面 Word。两份相同字节的 PDF 无法验证跨环境兼容性。结构检查中的跨页表格如缺少真实分页证据，仍为未实测。
- 批处理示例为 `python scripts/main.py --batch scan proof.pdf --strict --out visual-strict`。0 表示命令正常完成，严格模式下代表范围内通过。1 为操作失败，2 为命令语法错误，3 为严格检查未通过或证据不足。1 和 2 在标准错误流输出带 `error` 的 JSON，详细信息可能含路径。原有不带 `--batch` 的严格模式仍返回 2。

## English quick reference

For reports without chapters, any two of Report Title, Prepared by and Date in the first ten top-level paragraphs can protect the opening block. Repeated dates count once. Check the first body paragraph and set `protect_through` for a single category, values on separate lines or extra signatures. A boundary notice showing `body` can refer to a paragraph that was edited. Check the changes. Size-only edits preserve superscripts, subscripts and other protected runs.

The CLI, full reports, HTML and `summary.json` share the same warning codes. The optional top-level JSON array `warning_codes` uses `mapping.uncertain` for role or boundary review and `plan.unbound` for an unbound plan. Also check the verdict and findings. Use `--require-bound-plan` to reject unbound plans.

The legacy flat plan `{"captions":{}}` works by default without document binding. A wrapper such as `{"modules":{"captions":{}}}` always requires a matching `source_sha256`. An empty or stale digest is rejected in both modes. A bound map cannot bind a separate plan. With `--require-bound-plan`, flat plans are rejected and the external plan must cover every native module configured by the profile. Regenerate the plan with `inspect` and verify the target positions. Read-only audits leave typed equation numbers intact and never create bookmarks.

Use `scan proof.pdf --expect-font Helvetica --out font-check` for a document-wide PDF BaseFont check. Repeat the option for additional required names. Reports use the order of the options. Missing names may indicate aliases or outlines. No readable font names means the check is untested. Scan also flags some foreground overlaps and parallel rules crossing a crop edge. Review the proof visually, including any clipped text inside cells.

Clusters of student and course labels can indicate front matter, including fields in early tables. Inspect the target file and confirm its boundary. In its own map, assign the first chapter to `h1` or set `"protect_through": 8` to lock the first eight top-level paragraphs. Use the actual count. Tables are indexed separately. Review any cell or table operations independently.

Confirmed h1 headings such as `1. Scope` or `1． 方法` can drive caption and equation fields. A typed list alone does not authorize a chapter. Keep the manual heading by leaving numbering off. Native decimal numbering uses 1 without the trailing dot.

Use a virtual environment and the full dependencies for demos and PDF checks. Run `python scripts/main.py --check-env` by itself. Exit 0 confirms core imports only. Review the individual capabilities. The check never starts Word.

The commands above use synthetic names. Keep the generated file hashes intact and choose new output folders. Treat inspection files, configuration, logs and reports as private.

- **Mixed samples.** Inspect the template and draft separately. Use `--preview` only if local text excerpts are acceptable. Check `conflict_examples` in the template evidence. In the template's `samples.json`, set `roles` to a selection such as `{"body":[4,8,10]}` and pass the file to `learn --samples`. Other roles retain their own samples. Protect exceptions in the draft's own map. Selection changes learning only.
- **Stable targeting.** Edit only `modules` in the inspected draft's `native-plan.json`. Add `--require-bound-plan` to reject legacy or stale plans. Audit first. Writing needs both module permission and `--enable-native`. Use the new result map and recheck plan together after edits. Map a genuine chapter heading to `h1` before converting typed chapter captions. A caption alone cannot establish the chapter.
- **Headers and footers.** Select `--parts header,footer` for plain slots or add `body` for body text and tables. For confirmed corrections use `--parts header --literal --expected-count 2` with one exact replacement such as `{"Example Scholl":"Example School"}`. Counts refer to occurrences in distinct referenced parts, independent of displayed page count. Fields, text boxes and other complex paragraphs remain protected.
- **Equations.** Choose `--math-engine portable` for basic presentation MathML tokens, rows, fractions, roots and scripts without Office. Unsupported attributes and structures are rejected. Verify meaning visually. The default Office engine still needs a licensed local stylesheet.
- **PDF checks.** The first two pages are screened for common cover labels and missing horizontal rules. Add `--expect-cover-lines` only when the design requires rules. Intentional splits, borders and scanned pages need manual review. Word rendering still needs Windows and desktop Word. Compare independently exported proofs.
- **Automation.** Put `--batch` before the subcommand. Operation and usage failures produce JSON on stderr with exit codes 1 and 2. With `--strict`, a non-passing report exits 3 in batch mode and 2 otherwise. Always read the verdict in non-strict mode.

## LibreOffice Math

用完整 Python 依赖运行[自测脚本](../examples/math_probe.py)。下面的 Linux 示例只打开自测生成的文件。请从项目根目录执行，使用全新的工作目录和独立的 LibreOffice 配置。工具自身不启动 LibreOffice。

Use the full Python dependencies and a fresh directory. Run from the project root. Only the explicit shell command below launches LibreOffice, using its own profile and synthetic files.

~~~sh
python scripts/main.py --check-env
python examples/math_probe.py make probe-docx
mkdir probe-pdf
profile=$(python -c 'from pathlib import Path; print(Path("probe-profile").resolve().as_uri())')
soffice "-env:UserInstallation=$profile" --headless --convert-to pdf --outdir probe-pdf probe-docx/*.docx
python examples/math_probe.py check probe-pdf
~~~

`libreoffice_math` 只检查 PATH 启动器旁的文件，不读取稿件或启动程序。`component_missing` 表示找到 Writer 但未发现同目录的公式库。在 Ubuntu 上可请管理员核实与 Writer 匹配的 `libreoffice-math` 包。自定义安装、容器或启动脚本可能无法定位。不要混装不同来源的组件。

六份样例与一份空白对照须用同一程序和设置导出。检查成功只说明预期位置出现了额外墨迹。空白、缺文件、页面大小不一致或异常差异都要复核。仍需目视核对分式、根号、上下标、希腊字母和积分限。实际稿件须另行验收。

The environment check inspects files next to the launcher on PATH. `component_found` means a library was found. `component_missing` means Writer was found without the adjacent Math library. Check the matching Math component from the same distribution, such as Ubuntu's `libreoffice-math`. A wrapper can report `unknown`, a missing launcher `not_found`, and missing core dependencies `not_checked`.

Export all seven files with identical settings. Exit 0 means all six formulas added ink in the expected region compared with the blank control. Missing files or inconclusive differences need review. Inspect the symbols, radicals, scripts, fractions and limits visually. Check actual documents separately.

