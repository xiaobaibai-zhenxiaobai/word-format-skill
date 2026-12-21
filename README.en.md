# Word Format Skill · v0.1.0-beta.1

[中文](README.md) · [Install and upgrade](INSTALL.en.md) · [Changelog](CHANGELOG.md) · [Known issues](KNOWN_ISSUES.md) · [Feedback](FEEDBACK.md)

[Download the pre-release and checksum](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.1) · [Report a bug or suggest a feature](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose) · [Report a security concern](SECURITY.md)

Learn formatting rules from a Word template, check a different document and apply selected changes to a new DOCX. The local CLI and the Codex skill use the same scripts. Checking document structure locally requires no Word installation, account or online service.

**Start with the synthetic example.** This Beta is intended for template learning, read-only checks and scoped changes. Keep the original and check pagination and references in the target application before submitting or printing.

## Try the complete workflow

Follow the [installation guide](INSTALL.en.md) for the full dependencies. Run these PowerShell commands in the folder containing `SKILL.md`. On macOS or Linux replace the interpreter at the start of each line with `.venv/bin/python`. No personal documents are needed. Each output folder and profile version must be new.

~~~powershell
.\.venv\Scripts\python.exe examples/make_demo.py artifacts/demo-en --language en
.\.venv\Scripts\python.exe scripts/main.py inspect artifacts/demo-en/draft.docx --out outputs/en-inspect
.\.venv\Scripts\python.exe scripts/main.py learn artifacts/demo-en/template.docx --library library --name demo-en --kind business --version v1
.\.venv\Scripts\python.exe scripts/main.py audit artifacts/demo-en/draft.docx --profile library/demo-en/v1 --out outputs/en-before
.\.venv\Scripts\python.exe scripts/main.py apply artifacts/demo-en/draft.docx --profile library/demo-en/v1 --layout --out outputs/en-after --strict
~~~

1. Review `outputs/en-inspect/inspection.json`. The `learn` command stores shared settings under `library/demo-en/v1`.
2. Open `outputs/en-before/report.en.html`. The draft has 11 deliberate differences, so the initial verdict should be **Failed**. This read-only audit creates no edited document.
3. Open `outputs/en-after/formatted.docx` and the adjacent `report.en.html`. Expect 11 changes and 28 checks passed, with **Passed in scope**. The original `artifacts/demo-en/draft.docx` stays intact.

## Use your own template

Switch to copies of a trusted template and a test manuscript. Choose a new library name, revision and output paths. Quote paths that contain spaces. Inspect both files separately and verify the cover, table of contents, body, tables and appendices.

| Goal | How to proceed |
| --- | --- |
| Check without edits | Run `audit` with `--profile`. Add `--all-checks` to inspect the six native operations. |
| Correct paragraph roles | Edit the input's own `map.json`, keeping its digest, and pass it with `--map`. The template and manuscript have different paragraph positions. |
| Resolve inconsistent samples | Review `conflicts` and `review` in the profile. Use confirmed rules and `revise` to create a new version. |
| Change only headings | Use `--roles h1 --only "bold,size_pt"` for level-one bold and size. Keep page and structural edits separate. |
| Update page geometry | Explicitly enable `--layout`. For multiple sections, verify their number and order before adding `--match-sections`. |
| Fill a fixed form | Use `fill` for single-line values in double-brace slots. The result is `filled.docx`. |

Use separate profiles for each institution, document type and revision. Available kinds are `thesis`, `course`, `paper`, `business` and `generic`. A4 and US Letter dimensions come from the template or explicit rules. Profile page measurements use millimetres. Use `--cells` to select tables and header rows after inspection. For example, `--cells 1:1` selects the first table with one header row.

### Revise, compare and fill the sample

These commands list profiles, create v2, compare revisions, adjust only the heading, fill a form and apply header and row settings to the filled copy. The last step uses an explicit native plan for the synthetic form only.

~~~powershell
.\.venv\Scripts\python.exe scripts/main.py list --library library
.\.venv\Scripts\python.exe scripts/main.py revise library/demo-en/v1 --rules examples/revision.json --library library --name demo-en --version v2
.\.venv\Scripts\python.exe scripts/main.py diff library/demo-en/v1 library/demo-en/v2
.\.venv\Scripts\python.exe scripts/main.py apply artifacts/demo-en/draft.docx --profile library/demo-en/v2 --roles h1 --only "bold,size_pt" --out outputs/en-heading
.\.venv\Scripts\python.exe scripts/main.py fill artifacts/demo-en/form.docx --values artifacts/demo-en/values.json --out outputs/en-form
.\.venv\Scripts\python.exe scripts/main.py apply outputs/en-form/filled.docx --native examples/table-flags.json --enable-native --out outputs/en-table
~~~

## Native operations and proofs

| Operation | Check before writing |
| --- | --- |
| Heading numbers | Confirm levels 1–9, prefixes and existing lists. |
| Sections and page numbers | Check section breaks, headers, footers, page starts and notes. |
| Captions | Verify chapter numbering, bookmarks and the intended object. |
| Equations | Check native math objects, labels and references. Inspect long formulas visually. |
| Tables | Check repeated headers, row breaks, numeric alignment and continued tables. Merged and nested cells may prevent restructuring. |
| References | Verify entry boundaries and citation targets. Preserve citation manager fields. |
| Page proofs | Word can reopen a trusted copy and export PDF. Inspect flagged pages, missing glyphs and spacing. |
| Compatibility | Compare independently exported PDFs of the same document. |

After a structural edit, use `result-map.json` and `recheck-native.json` to audit the output. Check new positions before authorizing another write. Replaying old coordinates can target a different paragraph or table.

## International numbering

Save this read-only example as plan.json. For your own file, run `.\.venv\Scripts\python.exe scripts/main.py audit draft.docx --native plan.json --out outputs/check`.

~~~json
{
  "numbering": {"mode":"chapter","language":"en","suffix":":"},
  "captions": {"separator":"."},
  "equations": {"separator":"."},
  "bibliography": {"style":"numeric"}
}
~~~

This example expects headings like Chapter 1: Methods, followed by 1.1 Data. Use en, de, fr, es or it for Chapter, Kapitel, Chapitre, Capítulo or Capitolo. Omit suffix for Chapter 1 Methods. A period is also supported. Map localized headings to h1, h2 and so on when necessary. Roman numerals, appendix labels, mismatched prefixes and complex headings require review. Conversion creates a list starting at one and can renumber gaps. Verify the displayed numbers and the surrounding text in Word. To write, add `"apply":true` only to confirmed operations and use the apply command with --enable-native and a new output directory.

Caption and equation links support chapter-based numbers such as Table 1.2 and Eq. (1.3). A document-wide sequence such as Figure 7 may be converted to chapter numbering if caption writes are enabled. Review the numbering convention first. Numeric bibliography checks focus on bracketed entries and first-citation order. They do not certify APA, MLA, IEEE or any publisher's style. Native citation conversion uses superscripts and needs explicit source locations. Leave it disabled for inline or author–date conventions.

### Optional formula and proof examples

Use these commands only with the trusted synthetic example above. The `math` command needs a local Office conversion stylesheet. Rendering requires Windows, PowerShell and desktop Word. You can use `scan` and `compare` with existing PDFs without starting Word.

~~~powershell
.\.venv\Scripts\python.exe scripts/main.py math artifacts/demo-en/math.docx --slot "{{eq}}" --formula examples/fraction.mml --out outputs/en-math
.\.venv\Scripts\python.exe scripts/main.py render outputs/en-table/formatted.docx --trusted --out outputs/en-proof
.\.venv\Scripts\python.exe scripts/main.py scan outputs/en-proof/proof.pdf --out outputs/en-pages
~~~

For comparison, export the same document independently on both systems, then use `compare first.pdf second.pdf --out outputs/compare`. The [native reference](references/native.md), [formula reference](references/mathinput.md) and [proof notes](references/proof.md) provide more detail in Chinese.

## Read the results

The offline pages `report.en.html` and `report.html` link to each other. The English and Chinese JSON files are `report.en.json` and `report.json`. Both retain the same check codes. The `checks` array contains final findings. The `changes` array records actions. Source text, font names and some technical values stay in their original language. Some English guidance refers to a detailed Chinese note.

| English verdict | CLI verdict | Recommended action |
| --- | --- | --- |
| Passed in scope | 范围内通过 | Verify rendered layout separately. |
| Failed | 未通过 | Inspect confirmed mismatches. |
| Review required | 需复核 | Resolve ambiguous items manually. |
| Insufficient evidence | 证据不足 | Check the scope or supply a missing proof. |

On supported commands, `--strict` returns 0 for a pass and 2 for the other three outcomes. Syntax errors can also return 2, so check for a newly generated report first. Operational failures generally return 1. Without strict mode, a successful run can still report mismatches.

Keep full reports, logs, files, maps and profiles private. For feedback, use the [local draft tool](FEEDBACK.md) with `summary.json`, which contains only the version, verdicts and counts.

## Development

With the full dependencies installed, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Tests use synthetic files. Desktop Word verification is separate. See the [source archive checklist](RELEASE.md) and [MIT license](LICENSE). User files, fonts, Office resources and third-party dependencies are outside the source archive.
