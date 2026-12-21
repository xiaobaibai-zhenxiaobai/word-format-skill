# 更新记录 · Changelog

[中文说明](README.md) · [English guide](README.en.md) · [已知问题 / Known issues](KNOWN_ISSUES.md)

## v0.1.0-beta.2 · 本地候选版 / Unreleased

- 无章商务报告仅有两类封面字段时也可触发保护。减少页脚页码的孤字误报。命令行、双语报告及摘要统一使用固定风险代码。区分旧式扁平计划、缺失摘要和过期摘要，解释只读检查不创建公式书签。PDF 新增前景覆盖、平行线越界风险及可选的 `--expect-font` 检查。[查看适用范围](references/proof.md)。
- Protected business covers with two field categories. Reduced false alarms on page numbers and aligned warning codes across the CLI, reports and summary. Clarified native plan and equation audit messages. PDF checks flag potential foreground overlaps, cropped rules and missing requested font names. See [scope and limitations](references/portable.md).

- 加强封面、评语和签字区的默认保护。已确认的一级标题支持半角或全角点号。PDF 可识别与值紧连的常见字段，并提示部分跨页情况。新增 LibreOffice Math 组件检查和六组公式导出对照。
- Added front matter safeguards, dotted chapter prefixes on confirmed headings, checks for filled cover labels and a LibreOffice Math export probe. Chained regressions cover selective edits and all six native modules with an actual table split.

- 可从同一模板选择代表段落，查看冲突来源。绑定文档摘要的专项计划会拒绝过期坐标。支持将已确认为一级标题的“一、”式章号用于题注。未确认的重复题号保留待核。
- 支持指定页眉页脚槽位、按次数核验的原文替换、基础 MathML 离线导入、封面拆页和填写线风险提示。PDF 行组优先使用文字基线，减少行尾标点被误判为孤行。新增环境检查与可选批处理退出码。详见[跨平台操作](references/portable.md)。
- Choose representative paragraphs, inspect conflicting samples and bind native plans to a document digest. New options cover plain header and footer text, basic MathML, cover checks, environment diagnostics and machine-readable command errors. See the [cross-platform guide](references/portable.md).

## [v0.1.0-beta.1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) · 2026-12-21 · 预发布版 / Pre-release

这是首次公开的 Beta 预发布版。下列变更以最初的本地 v0.1.0 为基线。

### 使用者会看到的变化

- **安装与示例**。增加中英文安装教程、英文示例生成器和升级回退步骤。命令行 `--version` 及报告中的工具版本均为 `0.1.0-beta.1`。
- **格式保护**。在样式继承异常、段内混合强调、模板冲突和部分受保护对象上更保守。限定角色和属性时独立验收。保存后逐部件核验，交付前检查文件一致性。
- **连续操作**。结构写入后可用输出映射和复查计划核对新位置。减少中断留下残缺交付目录的风险。Word 校样增加取消、选项恢复和进程退出检查。
- **国际化**。新增英文 HTML、英文 JSON、双语摘要。支持显式选择英文、德文、法文、西班牙文或意大利文章号，补充外文题注、公式号、续表和数字引文检查。
- **反馈与分发**。增加本地反馈草稿、双语安全政策和分发白名单。采用 GitHub 用户名 xiaobaibai-zhenxiaobai 署名。构建时核对完整 MIT 许可与署名。
- **升级提示**。原有中文报告文件名保留。工具版本与 `learn --version v1` 的模板版次相互独立。旧模板库先复制再检查。保守保护可能令原先可写的项目转为待复核。

### Changes for users

This is the first public Beta. The comparison baseline is the original local v0.1.0 build.

- **Setup and examples.** Added bilingual installation and rollback instructions and an English demo. The CLI and reports identify the tool as `0.1.0-beta.1`.
- **Formatting safeguards.** Improved handling of unresolved style inheritance, mixed emphasis, template conflicts and protected objects. Scoped checks follow the selected roles and properties. Saved parts and delivery copies are checked.
- **Repeated runs.** Output maps and review plans help verify new positions after structural edits. Staged delivery reduces partial output after interruption. Word proofing adds cancellation, option restoration and process exit checks.
- **International use.** Added English HTML and JSON, a bilingual summary, explicit English, German, French, Spanish and Italian chapter labels, localized caption and equation references, continued tables and numeric citation checks.
- **Feedback and packaging.** Added offline drafts, a bilingual security policy and a reviewed archive inventory. The MIT notice credits the GitHub username xiaobaibai-zhenxiaobai. The builder checks the complete notice and attribution.
- **Migration.** Existing Chinese report filenames remain available. The tool version is independent of the profile revision in `learn --version v1`. Audit a copy of older profiles before writing. Additional safeguards can now return manual review.

## v0.1.0 · 本地基线 / Local baseline

最早的本地源码包提供模板学习、版本管理、只读检查、局部修改、六个原生专项、表单与校样功能。此前的本地验证版本不代表已对外发布。

The initial local source archive provided versioned templates, read-only audits, scoped edits, six native operations, forms and proof checks. Previous internal builds were local validation snapshots.
