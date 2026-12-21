# Local source archive checklist

**[v0.1.0-beta.1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) · Pre-release · 2026-12-21.** Use the [changelog](CHANGELOG.md), [known issues](KNOWN_ISSUES.md), [feedback guide](FEEDBACK.md) and both installation guides ([中文](INSTALL.md), [English](INSTALL.en.md)) when preparing a local candidate.

Run from the project root with Python 3.11 or later. Use a new output path outside the source directory.

~~~powershell
python -m unittest discover -s tests -v
python tools/build_release.py ../word-format-skill-v0.1.0-beta.1.zip
~~~

The builder reads only the explicit FILES inventory, checks for linked paths, scans the UTF-8 text for several patterns such as local paths and credentials, fixes ZIP entry metadata, verifies the contents and prints SHA-256. It does not upload anything. To reproduce the published archive, check out the v0.1.0-beta.1 tag and use the same compression runtime. The main branch includes documentation updates made after the release.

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

[v0.1.0-beta.1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) 于 2026-12-21 作为预发布版公开。复现附件时请使用该标签和相同的压缩运行环境。主分支已更新发布后的说明。源码采用 MIT 许可证，署名为 `Copyright (c) 2026 xiaobaibai-zhenxiaobai`。变更时同步复核 LICENSE、许可摘要、本说明和相关测试。新版本需另行核实贡献来源和必要的上游声明。候选目录仅保留 ZIP 与 SHA256SUMS.txt，验收记录另存。

按清单构建，在独立目录解压安装，运行依赖检查、测试及中英文示例。核对 HTML 与 JSON、校验值和发布说明。清单包含[安全政策](SECURITY.md)，仓库专用的表单只保留在 .github 中。公开前核对敏感信息。启用 GitHub 私密漏洞报告后验证实际入口和通知设置。
