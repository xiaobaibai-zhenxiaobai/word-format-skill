# Word Format Skill · Format and proof Word documents

**v0.1.0-beta.3 local candidate, unpublished.** See which rules were actually checked by role. Apply paragraph shading, borders and tab stops or cell shading, borders and vertical alignment. Check East Asian spacing, punctuation flags and grids without changing them. Run `python scripts/main.py capabilities` and use `--require-coverage` for mandatory evidence. [Coverage and examples](references/coverage.md) · Public downloads below remain on Beta 2.

**Reading the verdict**　Check the warning at the top of the report. A qualified pass covers the selected rules. Use `--require-coverage` together with `--strict` to require evidence for a property.

[中文](README.md) · **[Download Beta 2](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.2/word-format-skill-v0.1.0-beta.2.zip)** · [SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.0-beta.2/SHA256SUMS.txt) · [Install or upgrade](INSTALL.en.md) · [Changelog](CHANGELOG.md) · [Try the demo](#try-the-complete-workflow)

**Start with a Word template. Find the differences, then choose exactly what to change.** Adjust the font size of level-one headings, or connect chapter numbering, captions, equations, continued tables and citations across a manuscript. Word Format Skill saves a new DOCX, reopens it to check the result and produces searchable English and Chinese reports.

[Describe the job in Codex](#prompts-to-try-in-codex) or use the local CLI. Once dependencies are installed, you can learn a template, audit a DOCX, apply formatting and scan an existing PDF offline. Refreshing fields and exporting through desktop Word requires Windows.

**[v0.1.0-beta.2 pre-release](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0-beta.2)**　Select representative paragraphs from inconsistent templates, protect business covers with two field categories, check that a plan belongs to the current draft and import basic MathML on Linux. Screen PDF proofs for split covers, possible overlays, cropped table rules and missing expected fonts. [Cross-platform guide](references/portable.md) · [Known issues](KNOWN_ISSUES.md)

**One manuscript, three passes.** A synthetic document contained 100 paragraphs, 9 tables, 13 inline objects and 2 sections. With chapter headings confirmed, the first pass handled **20 captions and 16 references**. The next two passes made **zero further edits**. In the PDF exported by Word, all 16 links led to the correct caption pages. [Six native operations](#six-native-word-operations) · [Feedback](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose) · [Private security reports](SECURITY.md)

## Before and after

[Equations](#editable-equations) · [Continued tables](#continued-tables) · [Citation links](#citation-links) · [Bilingual reports](#bilingual-reports) · [All features](#what-would-you-like-to-do)

The first three comparisons show excerpts from desktop Word exports of the same synthetic measurement report before and after formatting. The colored boxes and arrow are annotations added for this guide.

### Editable equations

The first equation in the chapter had a typed label of (1.9). The equation tool centers the formula, moves its number to the right margin and updates both the label and the reference in the text to (1.1). The fraction, overbar and subscripts remain editable in Word.

![The left-aligned equation and typed number become a centered Word equation with a right-aligned label matching Eq. (1.1) in the text.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/equation-en.png)

### Continued tables

Page 2 ends at S05. After confirming the break at S06 in the proof, we split the table there. Page 3 now starts with “Table 1.1 (continued)” and all four column headings. All ten data rows are preserved.

![The same table across pages 2 and 3, first with unlabeled data on page 3, then with a continuation label, repeated column headings and three-line styling.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/table-en.png)

### Citation links

*Grid Sampling* is cited first, so it moves from entry 2 to entry 1. Typed numbers become linked superscripts. In Word for Windows, Ctrl-click the superscript to jump to its bibliography entry. The arrow shows the first link’s destination.

![The first citation changes from a typed 2 to a superscript 1. The arrow points to Grid Sampling in its new position at the top of the bibliography.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/references-en.png)

### Bilingual reports

These excerpts come from the [Book exchange demo](#try-the-complete-workflow). The audit found 11 mismatches. After editing, all 28 checks passed in scope. Search for `style.size_pt` in both reports to see the heading change from 12 to 16 pt and the body text from 10 to 12 pt. Each run produces both language versions.

![The English audit shows two font-size mismatches. The Chinese recheck shows the heading and body text at their target sizes and 28 checks passed.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/f2f0f1c07cabd7f3967900b77e65e97d93c0820e/docs/showcase/reports-en.png)

## What would you like to do?

| Task | How it works |
| --- | --- |
| Match a thesis to a sample document | Trace inherited styles in a DOCX or DOTX template. Learn separate rules for abstracts, keywords, headings, body text and references. See where samples disagree before adopting a rule. |
| Fix headings in an otherwise finished draft | Pick paragraph roles and individual properties, such as font, size, weight, line spacing, indentation or paragraph spacing. Mark front matter to protect it from routine style edits. |
| Keep up with changing submission guidelines | Save versions, compare requirements and revise individual rules. Inspect the values behind each rule in `evidence.json`. |
| Reuse a monthly report | Fill single-line slots such as `{{month}}` in paragraphs, tables and plain headers or footers. Require an exact match count for a literal correction. Complex fields and text boxes stay protected. |
| Check a document before submission | Run a read-only audit. See the location, actual value, expected value and items needing review. Check the PDF page by page or compare exports from two computers. |

**Will a size change erase bold emphasis?** Consider a paragraph with one bold phrase and a uniform font size. If you request both a size and a weight change, the style pass changes the size, keeps the existing emphasis and flags the mixed weight for review. [More on mixed formatting and inheritance (Chinese)](references/styles.md)

## Work with an inconsistent template

Suppose a sample report mixes 12 pt paragraphs with 10.5 pt quotations and table notes. You can trace the examples before deciding which rule belongs to the body.

1. **Locate the conflict.** Run `inspect` and `learn` on the template. Use `conflict_examples` in `evidence.json` to find the paragraphs behind each value. Keep any short text previews from `--preview` private.
2. **Choose examples for one role.** Preserve the digest in the template’s `samples.json`, set a selection such as `"roles": {"body": [4, 8, 10]}` and create another version with `learn --samples`. Other roles still learn from their usual examples. The target draft has its own map and edit scope.
3. **Protect the cover and inline formatting.** Confirm the first body paragraph. Any two of Report Title, Prepared by and Date can trigger cover protection. Set `protect_through` for a single field, a value on another line or extra signatures. Use `--roles body --only size_pt` to change body size while preserving superscripts, subscripts and protected character styles.
4. **Verify the targets.** Choose operations in the draft’s `native-plan.json`. Add `--require-bound-plan` to reject stale paragraph or table positions. Recheck the saved copy with its new map and plan after splitting tables or inserting sections, then verify page numbers, equations and links in the proof.

[Sample selection and binding](references/portable.md) · [Profiles and versions](references/profiles.md) · [Native options](references/native.md)

## Six native Word operations

| Operation | What you can do | What to verify |
| --- | --- | --- |
| Heading numbers | Turn typed headings such as `Chapter 1` and `1.1` into Word lists and outline levels 1–9. Choose Chinese, English, German, French, Spanish or Italian chapter labels. | Check existing lists, skipped levels and appendix labels. |
| Sections and page numbers | Use Roman numerals in front matter and restart at 1 in the main text. Set paper size, orientation, margins, chapter headers and page fields by section. Adjust footnote and endnote fonts. | Verify section breaks, inherited headers and first-page settings. Complex headers are preserved. |
| Figure and table captions | Check for captions below figures and above tables. Number each series by chapter and link mentions such as “see Figure 2.3” to the caption using bookmarks and cross-references. | Resolve duplicate numbers. Moving a caption requires a selected, simple adjacent object. |
| Equations | Center editable Word equations with right-aligned numbers and link references in the text. Import MathML or a supported subset of LaTeX. | Basic MathML works in portable mode. The default engine needs a local Office stylesheet. Check long equations for overlap with labels. |
| Tables | Repeat headers, keep rows together, set column widths, align decimals and apply a three-line table style. Create continued tables at confirmed row breaks. | Use simple rectangular tables for restructuring. Check merged cells, nested tables and final page breaks separately. |
| References | Find duplicates, uncited entries and first-citation order issues. Reorder a numeric bibliography by first use and link superscript citations to their entries. | Confirm citation spans. Handle author–date citations and reference manager fields separately. Verify sources yourself. |

All six operations support read-only checks. [Choose which operations to enable](#enable-native-operations) before making any structural changes.

## Two ways to check PDF proofs

- **Inspect one export.** `scan` flags pages with possible missing glyphs, field errors, clipped text or images, blank pages, unusual gaps and headings separated from their text.
- **Compare two exports.** `compare` checks page count, paper size, text, fonts, character positions and page images across independent PDFs of the same draft. This can reveal layout shifts even when the words match.

**Check the cover, tables and fonts together.** Add `--expect-cover-lines` when the design calls for form lines. Repeat `--expect-font` for each expected PDF font name. In a Python environment with the full dependencies, substitute your file and font for those below.

~~~sh
python scripts/main.py --batch scan proof.pdf --expect-cover-lines --expect-font SimSun --strict --out preflight
~~~

The scanner flags some overlays, parallel lines crossing the crop box and missing expected fonts. It checks the line above a likely page number for stranded characters. A font name can occur in the file even when some glyphs use a substitute. Run the [LibreOffice Math export checks](references/portable.md#libreoffice-math) before relying on equation output. [PDF checks and limits](references/proof.md)

Use existing PDFs directly. To make a proof from a trusted file, `render` uses desktop Word on Windows to update common fields in a temporary copy, save it, reopen it and export a PDF. **Check pagination and references in the target application before printing or submitting.**

### Prompts to try in Codex

> Use Word Format Skill to check draft.docx against thesis.dotx. Show me conflicting examples in the template and list differences by paragraph. Leave my draft unchanged.

> Match only the size and weight of level-one headings to the template. Keep the cover, body text and page numbers intact. Save a copy and show me what changed and what needs review.

> Compare the PDFs I exported at home and at the office. List the pages where pagination, fonts or text positions differ.

<details>
<summary>Find all 13 commands by task</summary>

| Task | Commands |
| --- | --- |
| Inspect structure and learn rules | `inspect` · `learn` |
| List, revise and compare profiles | `list` · `revise` · `diff` |
| Audit a file or edit and recheck a copy | `audit` · `apply` |
| Fill slots and insert editable equations | `fill` · `math` |
| Convert trusted legacy DOC files and export proofs with Word on Windows | `convert` · `render` |
| Inspect one PDF or compare two | `scan` · `compare` |

</details>

## Try the complete workflow

The included “Book exchange” demo creates a template and a draft with **11 deliberate differences**. After **11 changes**, the copy passes **28 checks** in scope. Here are a few of the changes you can reproduce.

| Location | Draft | Formatted copy |
| --- | --- | --- |
| “Book exchange” heading | Times New Roman, 12 pt, regular | Arial, 16 pt, bold |
| Both body paragraphs | Arial, 10 pt, 20 pt first-line indent | Times New Roman, 12 pt, 24 pt first-line indent |
| Left margin of section 1 | About 20 mm | About 30 mm with `--layout` |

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

## Enable native operations

Use `audit --native` with your plan to check it first. To write changes to a copy, use `apply` with `--enable-native` and set `"apply":true` in each operation you authorize.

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

This example expects headings like `Chapter 1: Methods`, followed by `1.1 Data`. Use `en`, `de`, `fr`, `es` or `it` for Chapter, Kapitel, Chapitre, Capítulo or Capitolo. Omit `suffix` for `Chapter 1 Methods`. A period is also supported. Map localized headings to `h1`, `h2` and so on when necessary. Roman numerals, appendix labels, mismatched prefixes and complex headings require review. Conversion creates a list starting at one and can renumber gaps. Verify the displayed numbers and the surrounding text in Word.

Caption and equation links support chapter-based numbers such as Table 1.2 and Eq. (1.3). A document-wide sequence such as Figure 7 may be converted to chapter numbering if caption writes are enabled. Review the numbering convention first. Numeric bibliography checks focus on bracketed entries and first-citation order. They do not certify APA, MLA, IEEE or any publisher's style. Native citation conversion uses superscripts and needs explicit source locations. Leave it disabled for inline or author–date conventions.

### Optional formula and proof examples

Use these commands only with the trusted synthetic example above. The default `math` engine needs a local Office stylesheet. Add `--math-engine portable` for the MathML example without Office. Rendering requires Windows, PowerShell and desktop Word. You can use `scan` and `compare` with existing PDFs without starting Word.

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
| Passed in scope (some properties unverified) | 范围内通过（部分属性未核验） | Check the names in the warning. |
| Passed in scope (legacy profile without inventory) | 范围内通过（旧模板缺少属性清单） | Relearn the source template as a new profile version. |
| Failed | 未通过 | Inspect confirmed mismatches. |
| Review required | 需复核 | Resolve ambiguous items manually. |
| Insufficient evidence | 证据不足 | Check the scope or supply a missing proof. |

With `--strict`, a passing report returns 0 and other verdicts return 2. Put `--batch` before the command to distinguish a non-passing strict report (3), invalid arguments (2) and operation errors (1). Always read the verdict in default mode.

The optional `warning_codes` array in `summary.json` flags uncertain roles or front matter (`mapping.uncertain`) and unbound plans (`plan.unbound`). Review the map and planned positions before continuing.

Keep full reports, logs, files, maps and profiles private. For feedback, use the [local draft tool](FEEDBACK.md) with `summary.json`, which contains only the version, verdicts, counts and applicable predefined warning codes.

## Development

**Beta 2 verification.** All 256 tests passed on Windows with Python 3.11 and 3.12. On Linux under WSL with Python 3.12, 254 passed and two tests requiring an Office stylesheet were skipped. On separate three-page proofs exported by Word and LibreOffice, the scanner flagged only the genuine short line on page 2. Check custom footers and complex tables visually.

With the full dependencies installed, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Tests use synthetic files. Desktop Word verification is separate. See the [source archive checklist](RELEASE.md) and [MIT license](LICENSE). User files, fonts, Office resources and third-party dependencies are outside the source archive.
