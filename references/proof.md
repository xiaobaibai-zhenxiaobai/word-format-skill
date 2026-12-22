# 校样检查与跨环境比较

先保留定稿及其哈希，分别从需要验收的应用导出同一版本的 PDF。记录软件版本、操作系统和字体环境。不要用同一 PDF 的两份拷贝充当两套软件的结果。只有文件本身时，报告结论限于这两份校样。

前两页的常见封面字段会触发拆页筛查。填写线有明确要求时可加 `scan --expect-cover-lines`。见[适用条件](portable.md)。

## 本地 PDF 检查

安装 pypdfium2 5.x、Pillow 和 numpy。以下示例在项目根目录运行，实际文件名按需替换。输出目录必须尚不存在。

```text
python scripts/main.py scan word.pdf --out scan-report
python scripts/main.py scan word.pdf --expect-font SimSun --expect-font TimesNewRomanPSMT --out font-report
python scripts/main.py compare word.pdf wps.pdf --out compare-report --strict
```

### 识别范围与人工核对

- `VIS.tail` 查找靠近页底的短行。靠近底边、与上一行有明显间隔、位于中间或左右页边的独立数字可能是页码。检查末行时会先排除该数字，再核对上一行。位置稍高的数字还需相邻页相近位置出现连续编号，才按页码处理。紧跟正文的数字、非数字短行仍需复核。请人工确认页底独立的数字结果和特殊页码样式。
- `VIS.tail` checks the last body line above a likely page number. An isolated number near the bottom center or either margin can be a footer. Slightly higher numbers need a consecutive number at the same position on an adjacent page. Check isolated numeric results and unusual page numbering manually.

- `VIS.overlap` 根据绘制顺序查找后绘制的图像或实心填充区域是否覆盖先前文字对象的中心。背景图、透明图、图像留白以及刻意叠放都需结合校样判断。不能判断每个字的可读性。
- `VIS.grid_edge` 发现两条以上不同位置的平行细长线越过页面裁剪框。请查看表格是否缺边或少列。装饰线也可能触发。单元格内部截字、无边框表格和跨页行拆分需要另查。
- `VIS.font` 仅在指定 `--expect-font` 时出现，按命令中的顺序编号。使用目标 PDF 的 BaseFont 名称，忽略六字母子集前缀、空格和大小写。全稿任一页出现即可匹配。不读取本机字体库，也不根据系统回退字体推断原字体。未检出时需检查替代、别名和文字转曲。没有可读字体名时返回未实测。字体出现在文档里并不能证明每个字都用了目标字体。

以上是对页面直接对象的筛查。嵌套表单、扫描文字或特殊绘制方式可能漏检。仅在两套校样间比较字体集合时，可另用 `compare`。

脚本集成时可直接读取检查项列表。

```python
import sys
from pathlib import Path
sys.path.insert(0, "scripts")
from wordskill.proof import scan_pdf, compare_pdf

proof = Path("word.pdf")
rows = scan_pdf(proof)
rows.extend(compare_pdf(proof, Path("wps.pdf")))
for row in rows:
    if row["status"] != "通过":
        print(row["location"], row["actual"], row["expected"])
```

- 页面检查按物理页定位，查找裁剪边界外的文字及图片、疑似缺字和域错误，以及空页、过早换页、标题或图题分离。正文行组估算排除顶部 9% 和底部 8%。旋转页跳过行组定位。纯图页、复杂分栏和特意留白需人工核实。
- 比较检查页数、纸张尺寸与方向、去空白的可提取文字、字体集合、同序字符位置和 RGB 栅格。字节相同会标为“未实测”。文件字节不同也无法证明使用过两套排版引擎。
- 触发复核的默认阈值为纸张尺寸相差超过 1 pt、单轴字符中心位移超过 1.5 pt，或者两份校样墨迹并集中超过 10% 的像素有明显变化。比较图像按最长边不超过 1600 像素缩放。任意通道低于 238 视为墨迹，任一通道相差超过 48 视为明显变化。细线、极浅色和微小变更可能漏检。
- 单个 PDF 限 256 MiB、1 至 2000 页，单页最多 6 万个字符，单边上限 14400 个 PDF 坐标单位。优先处理可信本地文件。报告只记录数量、页码、偏移和问题类型，避免摘录原文。

## Windows 桌面 Word 校样

仅在获得用户对可信本地文档的明确授权后使用。优先保存正在编辑的其他文档，确保 PowerShell 脚本符合本机执行策略。DOCX 会预检外部资源关系、ActiveX 和常见外部数据域。旧版 DOC 无法预检所有外部引用和活动内容，来源不明时请先在受控环境转换。此工具不会解除加密、文档保护或策略限制。

```text
python scripts/main.py convert legacy.doc --trusted --out converted
python scripts/main.py render converted/converted.docx --trusted --out word-proof
```

也可在前一节的 Python 环境中直接调用。

```python
from wordskill.proof import convert_word, render_word

# 仅在需要转换旧版 DOC 时执行。所有目标文件必须尚不存在。
checks = convert_word(Path("legacy.doc"), Path("copy.docx"))
checks.extend(render_word(Path("copy.docx"), Path("word.pdf")))
checks.extend(scan_pdf(Path("word.pdf")))
```

脚本在独立的隐藏 Word 实例中禁用自动化宏，使用临时副本刷新常用域、保存、重开并导出 PDF。旧 DOC 转换阶段只另存重开。临时副本上的刷新不会写回源稿。若最终提交 Word 文档，仍需在交付副本保存更新结果、重开并以最终文件复验。

### 选项、超时与恢复

- 脚本不写入 Word 的“打开时更新自动链接”“打印前更新链接”和“打印前更新域”。DOCX 预检拒绝外部资源关系、嵌入对象、外部内容块、ActiveX 和常见外部数据域。预检无法穷举活动内容，仅处理可信材料。若打开时自动更新链接已开启，二进制 DOC 的自动转换和渲染会停止。旧 DOC 直接导出 PDF 时也检查打印前更新链接。建议先在受控环境中转换为 DOCX。
- 若开启打印前更新域且发现文档域，报告会提示核对导出值。只有 Word 重开稳定、PDF 页数一致且表号能对应到实际分页记录时，才解除相应表格的分页未实测提示。跨页表仍需核对续页起始行、重复表头和单行拆分。
- 开始时用临时空白文档的窗口识别本次进程，记录 PID 和创建时间。工作脚本在阶段间响应取消。480 秒超时或键盘中断后，先给脚本 15 秒关闭临时文档并退出。仍无响应时只停止本次 PowerShell 子进程。随后按本次进程身份等待最多 5 秒确认退出。无法核实则报错，不交付校样。
- 若 COM 卡死、脚本被外部强杀或系统断电，可能残留隐藏进程或临时副本。核对报错中的步骤、PID 和创建时间，先确认其他文档已保存，再处理残留实例。不要按进程名批量关闭 Word。工具无法还原旧版本在未记录原值时留下的历史设置。

“通过”仅代表对应自动检查未命中异常。遮挡、阅读顺序、公式语义、实际缺字、插件对象、印刷出血和页眉连续性均可能需要逐页查看。自动检测不能替代目标环境验收。
