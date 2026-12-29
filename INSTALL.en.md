# Install and upgrade · v0.1.1

[中文](INSTALL.md) · [User guide](README.en.md) · [Known issues](KNOWN_ISSUES.md)

**[Download v0.1.1 ZIP](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1.zip)** · [SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/SHA256SUMS.txt) · [Stable release](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.1)

Use the versioned release asset and its checksum in a new directory. GitHub’s automatic source archives have different checksums. The tested ZIP keeps the original “pending public release” wording. Use this page for the current version and digest.

~~~text
d8c040f2b2bf06d796ba3f84210f4279d94663c22bd81dab4b1cc2d57170a683  word-format-skill-v0.1.1.zip
~~~

In the installed environment run `python scripts/main.py --version`, `python scripts/main.py --check-env` and `python scripts/main.py capabilities`. Expect `0.1.1`, `parameter_counts.total` of 65 and the `word_properties` mapping. [Selection example](references/focus.md) · [Paired proofs](references/pairs.md)

## Choose a setup

| Task | Requirements |
| --- | --- |
| Run the example, tests and PDF checks | Python 3.11 or later and `requirements-full.txt`. Use a package index or compatible local wheels. |
| Inspect, learn or apply rules to existing DOCX files | Substitute `requirements.txt` below for lxml alone. Install the full requirements later for the demo generator. |
| Render with Word or convert a legacy DOC | Windows, desktop Word, PowerShell and trusted input. PDF checks also require the full dependencies. |
| Import math | Use `--math-engine portable` for basic MathML or a licensed Office conversion stylesheet for the default engine. LaTeX input also requires latex2mathml. See the [formula reference](references/mathinput.md). |

## Windows PowerShell

1. Place `word-format-skill-v0.1.1.zip` and `SHA256SUMS.txt` in a new folder. Open PowerShell there. Verify the source separately. A matching digest detects file changes but cannot identify the sender.
2. Check `py -3.11 --version`. If you have Python 3.12, substitute `py -3.12`. Without the launcher, check `python --version` and use `python` if it is 3.11 or newer.
3. Run each line and check that it succeeds. If you already have the source tree, start with the virtual environment command in the directory containing `SKILL.md`.

~~~powershell
$zip = ".\word-format-skill-v0.1.1.zip"
$expected = ((Get-Content -LiteralPath .\SHA256SUMS.txt -TotalCount 1) -split '\s+')[0]
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw "ZIP checksum mismatch" }
if (Test-Path -LiteralPath .\word-format-skill) { throw "Choose an empty folder" }
Expand-Archive -LiteralPath $zip -DestinationPath .
Set-Location -LiteralPath .\word-format-skill
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-full.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/main.py --version
~~~

The final two lines should print `No broken requirements found.` and `0.1.1`. No activation or system execution policy change is required. Continue with the [English synthetic example](README.en.md). Expect 11 deliberate mismatches before editing and a pass in scope afterwards. With core dependencies alone, try `.\.venv\Scripts\python.exe scripts/main.py --help`.

## macOS and Linux

These are suggested CLI steps for document structure checks. Core features were tested on Ubuntu 22.04 under WSL2. macOS remains untested. Use a new directory with just the ZIP and checksum file. Check the digest with `shasum -a 256 -c SHA256SUMS.txt` on macOS or `sha256sum -c SHA256SUMS.txt` on Linux. Continue only if it matches and Python is at least 3.11.

~~~sh
python3 --version
python3 -m zipfile -e word-format-skill-v0.1.1.zip .
cd word-format-skill
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-full.txt
.venv/bin/python -m pip check
.venv/bin/python scripts/main.py --version
~~~

In the user guide, replace each Windows interpreter path with `.venv/bin/python`. Desktop Word automation requires Windows.

## Optional Linux proof engine

Use trusted local files only. Install LibreOffice Writer, a matching Python UNO bridge and the document fonts. Typical Ubuntu packages include `libreoffice-writer` and `python3-uno`. Check the Math component for equations. Verify `soffice --version` and `/usr/bin/python3 -c "import uno"`. Substitute the vendor Python path when appropriate. Install the full dependencies first.

~~~sh
.venv/bin/python scripts/main.py --check-env --uno-python /usr/bin/python3
.venv/bin/python scripts/main.py finish draft.docx --require-toc --renderer libreoffice --uno-python /usr/bin/python3 --render --trusted --strict --out linux-proof
~~~

This example checks an existing TOC. For exit code 2, inspect `linux-proof/report.html`, `proof.pdf` and `pagination.json`. See [creating, refreshing and verifying a TOC](references/delivery.md).

## Optional Codex setup

First run the example in the separate CLI setup above. Skip this section for CLI-only use.

1. Choose one location from the [OpenAI skills guide](https://learn.chatgpt.com/docs/build-skills). Use `.agents/skills/` under a project for project-specific use or `$HOME/.agents/skills/` for personal use across projects. Check for existing copies with the same name.
2. Extract a fresh copy from the ZIP so the skill sits at `word-format-skill/SKILL.md` under the selected location. Leave generated environments, profiles and output files in your private working directory.
3. Check `/skills` in Codex CLI or type `$word-format-skill` to select the skill. If missing, check for a nested folder and restart the client. The skill and its Python dependencies are installed separately. If needed, specify the absolute path to the virtual environment's Python in the prompt.
4. Start with synthetic data. Try this request.

> Use $word-format-skill to learn a new profile from the supplied sample template and audit the sample draft. Report the CLI version, mismatches and items needing human review. Use a new project output directory. Leave both inputs unchanged and keep Word closed.

## Upgrade and rollback

- Extract into a new directory and create a separate environment. Check the version and demo before switching. Keep the earlier tree, profiles, plans and input files. Audit a copy of your profile library first and compare the results.
- For Codex, back up the previous skill outside the discovery locations before installing a replacement. To roll back, restore the earlier directory and interpreter. Avoid merging files from different versions.
- Recheck mappings and table positions before reusing any structural plan. To uninstall, preserve your work and profiles first, then remove the specific skill directory and its dedicated environment.
- See [troubleshooting](KNOWN_ISSUES.md) or [prepare a local feedback draft](FEEDBACK.md).

After installing the full dependencies, `python examples/focus_demo.py demo-selection` generates two files and their maps. To render a trusted synthetic document three times, run `python tools/check_rounds.py --renderer word --trusted --out rounds-word` on Windows or replace `word` with `libreoffice` for Linux. Set `--uno-python` if needed. Check the actual fonts, Writer and Math components separately. The package contains no fonts, Office software or third-party wheels.

## Check the optional samples

Download the [separate review kit](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1-regression-only.zip) and extract it next to the installed skill. See [both checksums and commands](RELEASE.md). If `--check-env --uno-python` reports `unavailable`, check that the specified interpreter can import `uno`. Then export a proof and inspect the PDF.
