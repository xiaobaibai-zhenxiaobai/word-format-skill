# 发布与重建 · Release and rebuild

## [Word Format Skill v0.1.0](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0) · 2026-12-28 · 正式版 / Stable

[ZIP](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0/word-format-skill-v0.1.0.zip) · [SHA256SUMS.txt](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0/SHA256SUMS.txt) · [安装](INSTALL.md) · [Setup](INSTALL.en.md) · [更新记录 / Changelog](CHANGELOG.md)

~~~text
559b3e8d728bb7ce1ebf11ea3391cd077cbb877d2705c36b709e433819cc3842  word-format-skill-v0.1.0.zip
~~~

本次发布保留验收通过的 110 个文件与 ZIP 原始字节。包内仍有“尚未发布”的打包时状态，公开说明见主分支。下载带版本号的附件及同批校验文件。GitHub 自动生成的源代码归档还含仓库专用文件，摘要不同。

The verified asset contains 110 files and keeps its original build-time status text. The current guides live on main. Download the named ZIP with its checksum. GitHub's automatic source archives also contain repository files and have different checksums.

从标签 `v0.1.0` 的干净检出目录执行以下操作，使用与发布包一致的压缩环境可重建相同字节。主分支的指南、图片和反馈表单会继续更新。验收时另建环境，检查两套排版引擎、[选区](references/focus.md)、[复原](references/advanced.md)和[双文件交付](references/pairs.md)。保留所有待复核提示，私有稿件和日志不进发行包。

Run these steps from a clean checkout of tag `v0.1.0` with the same compression runtime for byte-for-byte reproduction. Use separate environments to check both renderers, selections, resets and paired delivery. Keep review findings visible and keep private documents and logs out of the release. The guides, screenshots and issue forms on main evolve independently of the tag.

Run from the project root with Python 3.11 or later. Use a new output path outside the source directory.

~~~powershell
python -m unittest discover -s tests -v
New-Item -ItemType Directory -Path ../release-local
python tools/build_release.py ../release-local/word-format-skill-v0.1.0.zip
~~~

The builder reads only the explicit FILES inventory, checks for linked paths, scans the UTF-8 text for several patterns such as local paths and credentials, fixes ZIP entry metadata, verifies the contents and prints SHA-256. It does not upload anything. To reproduce the published archive, check out the v0.1.0 tag and use the same compression runtime. The main branch includes documentation updates made after the release.

Place a one-line `SHA256SUMS.txt` next to the ZIP. Use the printed lowercase hexadecimal digest, two spaces and the exact ZIP filename, with an LF line ending. The installation guides expect this pair. Keep test workspaces, local feedback and review logs separate.

## Attribution review

The [license file](LICENSE) uses the [MIT text](https://opensource.org/license/mit) and the credit `Copyright (c) 2026 xiaobaibai-zhenxiaobai`. Preserve the notice and terms. The builder checks the normalized license digest including the credit. Review any change alongside LICENSE_DIGEST, this checklist and the release tests.

1. Review the diff, inventory, authority to distribute the code and tests, and any third-party notices. Check the complete [MIT notice](LICENSE) in both the ZIP and the repository.
2. Check the contents manually for names, identifiers, private prompts, customer paths, document excerpts and secrets. Pattern checks have limited coverage. Keep third-party templates, Office resources, fonts, private profiles, proofs, reports, caches and virtual environments out of the package.
3. Extract into a new directory. Check that there is a single word-format-skill root with SKILL.md. Create a new environment there, install the requirements, run pip check, run the tests and follow the [English quick start](README.en.md). Check both HTML reports offline and verify the scope, change count and verdict against the JSON. Verify Word rendering separately on a trusted synthetic document.
4. Use reviewed counts and synthetic examples for routine feedback. Include the [security policy](SECURITY.md) in the ZIP. Check that Issues directs sensitive reports away from public forms. Repository owners must separately enable private vulnerability reporting and verify the private form on GitHub. Local files cannot activate this setting.

## Dependency scope

The source ZIP contains no bundled third-party libraries, converters, binaries, wheels or license grants for external documents. Dependencies are installed separately. Review the license files of the exact versions and any transitive or bundled components when preparing a different distribution.

| Component | Use |
| --- | --- |
| lxml | Core XML processing |
| python-docx | Synthetic examples and tests |
| Pillow, NumPy, pypdfium2 | PDF and visual checks |
| latex2mathml | Optional LaTeX input, separate installation |
| Microsoft Word and Office conversion resources | Optional desktop checks and formula conversion, supplied locally |

## 本地打包核对

本次正式版为 [v0.1.0](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0)。复现附件请使用该标签和相同的压缩运行环境。源码采用 MIT 许可证，署名为 `Copyright (c) 2026 xiaobaibai-zhenxiaobai`。变更时同步复核 LICENSE、许可摘要、本说明和相关测试。新版本需另行核实贡献来源和必要的上游声明。候选目录仅保留 ZIP 与 SHA256SUMS.txt，验收记录另存。

按清单构建，在独立目录解压安装，运行依赖检查、测试及中英文示例。核对 HTML 与 JSON、校验值和发布说明。清单包含[安全政策](SECURITY.md)，仓库专用的表单只保留在 .github 中。公开前核对敏感信息。启用 GitHub 私密漏洞报告后验证实际入口和通知设置。
