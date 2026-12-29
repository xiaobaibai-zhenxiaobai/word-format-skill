# Word Format Skill · Format and proof Word documents

[中文](README.md) · [Setup](INSTALL.en.md) · [Changelog](CHANGELOG.md) · [Selection examples](references/focus.md) · [DOCX and PDF](references/pairs.md)

**Start with a Word template. Find the differences, then choose exactly what to change.** Adjust the header fill in a single table or connect chapter headings, captions, equation numbers, continued tables and citations throughout a manuscript. Word Format Skill preserves the original, saves a new DOCX, reopens it to verify the changes and produces searchable English and Chinese reports.

**v0.1.1 · Local candidate, unpublished.** The previous public version is [v0.1.0](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.0). Follow the [installation guide](INSTALL.en.md) included with this build.

## What happens to “See Table 1” after renumbering?

With a confirmed chapter and a unique source label, the tool can change “Table 1 Results” to “Table 1-1 Results” and turn the number in “See Table 1” into a live Word reference. Sentences such as “Table 1 shows the results” are treated as prose. Review repeated labels, grouped citations and unresolved references before delivery. Ranges such as “Tables 1–3” and “Equations (1) through (3)” are kept for review. A singular expression such as “Table 1-3” is treated as a chapter-based label. Compare each original mention with the bookmark and the refreshed result.

- **Plan the edit.** `inspect` produces a text-free `guidance.json` with candidate body samples, outline suggestions when available, and object counts for all six native modules. Missing samples, code and unusually large size differences call for review.
- **Check the result.** `finish` carries earlier unresolved findings, looks for unlinked mentions and checks simple static contents entries against the PDF. Use `--fit-images` to shrink eligible oversized inline pictures proportionally. Use `--fix-images` to address clipping from an exact line height.
- **Check both environments.** The Linux diagnostic tests the UNO import. `verify-pair` distinguishes file integrity, the recorded verdict and current reference alerts. `compat` reports page, number, position and font differences for the same DOCX. Incomplete proofs carry a draft notice.

See [native operations](references/native.md), [proof checks](references/delivery.md) and [paired delivery](references/pairs.md). Keep the originals, plans and reports from each step.

## Change one value and verify what stayed intact

- **Check chapter numbers against the editor.** When two chapters each contain two tables, the second chapter starts at Table 2-1. Check the saved Word field results or live Writer bookmark and reference values against the DOCX, including unexpected title text or a counter continuing across chapters. See the [chapter prefix options](references/native.md) for headings such as Chapter 1: Methods.

- **Eight character effects.** Make the 2 in H2O a subscript while keeping the surrounding text and its emphasis. Choose single or double strikethrough, superscript or subscript, all caps or small caps. Set solid character shading or recolor an existing underline without changing its pattern.
- **Ten table settings.** Set four table defaults and four overrides for one physical cell. Keep an explicit zero distinct from inheritance. Repeat the first N rows or control whether rows may break across pages. Use a separate, document-bound selection for each file.
- **Six additional controls.** Put a border around a term, set automatic spacing before and after a paragraph independently, skip a line number in a numbered section or center a section vertically. Review all affected paragraphs before disabling proofing for an independent custom style. [Run the six-control example](references/advanced.md).
- **One editable copy and its proof.** Run `finish --deliver --render --trusted --strict` on a trusted DOCX. Even if no edits are needed the folder includes `formatted.docx`, `proof.pdf`, bilingual findings, page evidence and a manifest. `verify-pair` detects swapped files and reports the original verdict.
- **Check the same final DOCX in two environments.** `compat` compares Word and Linux LibreOffice deliveries for page count, page images, text positions, font names, TOC labels, table spans and source notes. A scoped pass in one application does not certify the other application, a phone or WPS.

Try `python examples/focus_demo.py demo-selection` and follow the [selection walkthrough](references/focus.md) for the first 18 properties. Run `python tools/check_extended.py --out trial-structure` to try the extra six. Together these 24 Word properties use 21 selection parameters. Three pairs of effects are mutually exclusive and two row controls reuse the table module. The 34 writable style and 10 page parameters keep their own scope.

Run `python scripts/main.py capabilities` and look up a familiar property in `word_properties`. This build maps **65 writable rule keys to 67 Word properties**. Line spacing has separate keys for points and multiples. Single and double strikethrough share one mode. See the [coverage guide](references/coverage.md) for scope and limits.

A page may shift while its printed number stays the same. The `compat` command separates the page carrying the TOC entry, the physical target page and its printed label. It lists entries that lack evidence separately. The proofs flag risks in section alignment, line numbering across sections and custom proofing settings.

[TOC comparison](#can-a-perfectly-aligned-contents-page-still-be-wrong) · [Before and after](#before-and-after) · [Edit a table header](#change-only-the-header-fill-and-vertical-alignment) · [Six native Word operations](#six-native-word-operations) · [Prompts for Codex](#prompts-to-try-in-codex) · [Cross-platform guide](references/portable.md)

## Can a perfectly aligned contents page still be wrong?

All 16 entries in this five-page example originally pointed to page 1. The headings were on pages 2–5. Beta 4 refreshed the index in LibreOffice on Linux and matched every entry to the body. These images are excerpts from the actual PDF exports.

| Direct export with stale labels | Refreshed and checked against the body |
| --- | --- |
| [![All 16 entries point to page 1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-before.png)](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-before.png) | [![The same entries now point to pages 2 through 5](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-after.png)](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-after.png) |

## From a template to a checked DOCX and PDF

- **Native tables of contents.** Create a Word field from a confirmed contents title and outline levels 1–3, or convert a simple static list that matches the headings. Align page numbers independently of heading indents. Read index entries inside content controls saved by LibreOffice without shifting paragraph IDs.
- **Pictures and source notes.** Find standalone inline pictures clipped by exact line spacing. Change the line height to a minimum while preserving image dimensions. Check where figures, captions, table endings and adjacent source notes actually land.
- **Short and long tables.** Keep selected short tables together where space allows. Configure repeating headers, protect rows and split continued tables at reviewed positions. Check the page range of each measured table in the proof.
- **Complex templates.** Trace style inheritance and separate cover forms, signature blocks and assessment sheets from data tables. For consistent numeric outlines, `inspect` can propose a file-bound `suggested-map.json`. Review it before passing `--map`. Missing body samples stay visible and bibliography styling stops at recognized appendix headings.
- **Page-level evidence.** `TOC.native` checks the field. `TOC.refresh` compares titles and cached labels after the index update. `TOC.pages` matches entries to body headings and printed numbers in the PDF. See `pagination.json` for the evidence, physical pages and file digests. A PDF scan alone cannot establish destinations.

**Three consecutive passes on one real report.** Windows Word produced 33 pages and Linux LibreOffice produced 34. Both verified **46 of 46** entries against their own layouts. Three printed page numbers differed between engines. Each recorded **54 → 0 → 0** changes and produced byte-identical DOCX files within that environment. The proofs still flagged whitespace. Writer also flagged a split cover and a blank page. Review the final layout in the target application.

### Try a trusted local copy

Install the full dependencies, activate the virtual environment and choose one command from the skill directory. These commands check a file with an existing native TOC. Use a fresh output folder for each run.

~~~sh
# Windows + desktop Word
python scripts/main.py finish draft.docx --require-toc --render --trusted --strict --out proof-word
# Linux + LibreOffice Writer + Python UNO
python scripts/main.py finish draft.docx --require-toc --renderer libreoffice --render --trusted --strict --out proof-linux
~~~

To update simple numeric labels in an authorized copy, add `--native-toc`. To create a new TOC, also supply `--insert-toc-after N` on the first run only. Use the inspected contents title paragraph for N. Choose repairs individually with `--align-toc`, `--fix-images`, `--bind-sources` or `--keep-tables`. Read the [delivery checks](references/delivery.md). Exit code 2 in strict mode calls for a review of mismatches, warnings or missing evidence in `report.html`.

### Reading a DOCX on a phone

Download the original file and switch to [Print Layout in Word](https://support.microsoft.com/en-gb/word/use-word-views-to-read-or-edit-your-document) or turn off phone reflow in WPS. Chat previews, screen reflow and missing fonts can change line breaks and pagination. Share the editable DOCX alongside a PDF verified in the target application. If the PDF is also clipped, check spacing, tables and page breaks in the source.

## Common formatting tasks

| Your document | What you can do |
| --- | --- |
| Thesis or research paper | Trace style inheritance in DOCX or DOTX templates and learn separate rules for headings, body text, abstracts and captions. Convert typed heading numbers, align editable equations and link figure references and numeric superscript citations to their targets. |
| Course or business report | Mark covers, assessment sheets and signature pages for protection. Standardize selected text while preserving local emphasis and scientific notation. Fill named slots in tables and ordinary headers or footers. |
| Long tables | Select tables and header rows. Style headers and data cells separately. Repeat headers, keep rows together, align decimals and create continued tables at confirmed row breaks. |
| Submission review | Compare actual and expected values by paragraph or cell. Locate potential overlays, cropped table rules and split covers in PDFs. Compare pagination, text positions and fonts across two exports of the same manuscript. |

**An 82-row table over three passes.** Combining paragraph and cell formatting with repeating headers and row protection produced **8 → 0 → 0** changes. Desktop Word reopened the file and exported four pages. All four retained the blue header, and all 80 numbered detail rows appeared in order. Check pagination in the application used for delivery.

After installation, template learning, DOCX formatting and existing PDF checks can run offline. Refreshing fields and exporting proofs through desktop Word requires Windows. [Known issues](KNOWN_ISSUES.md) · [Feedback](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/issues/new/choose) · [Private security reports](SECURITY.md)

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

## Change only the header fill and vertical alignment

Suppose the first row of table 1 is the header in both files. The template sets a light blue fill and vertical centering directly on populated, unmerged header cells. After [installation](INSTALL.en.md), check the table number and run the following from the project root. Use fresh output directories.

~~~sh
python scripts/main.py learn template.docx --cells 1:1 --name report --version v3 --library library
python scripts/main.py audit draft.docx --profile library/report/v3 --cells 1:1 --roles custom-t1-head --only cell_shading,cell_vertical_align --out before
python scripts/main.py apply draft.docx --profile library/report/v3 --cells 1:1 --roles custom-t1-head --only cell_shading,cell_vertical_align --require-coverage cell_shading,cell_vertical_align --strict --out after
~~~

`--cells 1:1` identifies one header row in table 1. `--roles custom-t1-head` selects that header, and `--only` limits edits to two properties. Our sample header cell had neither property set. The audit found two differences. Both checks passed when the tool reopened `after/formatted.docx` and read back fill `DDEEFF` and vertical alignment `center`. If the color comes from a theme or a table style, check for explicit values first.

## What can the tool change and verify?

Run `python scripts/main.py capabilities` for the current inventory. The counts below refer to rule keys, which vary in scope. [Property reference and examples](references/coverage.md)

| Scope | How to use it |
| --- | --- |
| 21 selection parameters | Use `--focus` for 24 properties across text, paragraphs, tables, cells, rows, sections and style proofing. |
| 34 writable style properties | In addition to fonts, indents and spacing, set paragraph shading, paragraph borders, tab stops, cell shading, cell borders and vertical alignment. Change selected edges while keeping other edges and unrelated tab stops. |
| 10 page settings | Opt in with `--layout` for page size, margins and related settings. Check the section mapping first. |
| 10 read-only settings | Check spacing between East Asian text and Latin letters or numbers, grid alignment, right-indent adjustments, line-break restrictions, word wrapping, punctuation overflow and compression, section grids and mirror margins. These checks leave text and settings intact. |
| 7 signals in the standard workflow | Locate highlighting, single or double strikethrough, hidden text, subscript or superscript, character shading and table style references. |

In `coverage.json`, `measured_by_role` lists properties compared, including mismatches. `excluded_by_role` identifies properties outside the selection. `unverified` tracks incomplete evidence, and `missing_required` singles out required properties that lack evidence. Existing profiles still work. Learn the original template under a new profile version to collect new evidence.

**Reading a qualified pass.** A report can pass within scope and still warn about partial checks (`coverage.partial`) or a missing inventory in a legacy profile (`coverage.legacy`). Both return 0 in strict mode. For automated checks, read `warning_codes` and use `--require-coverage` for essential properties. Missing required evidence returns 2 with `--strict` or 3 in batch mode. Run `audit` first. A strict exit code does not roll back files written by `apply`.

**One manuscript, three passes.** A synthetic document contained 100 paragraphs, 9 tables, 13 inline objects and 2 sections. With chapter headings confirmed, the first pass handled **20 captions and 16 references**. The next two passes made **zero further edits**. In the PDF exported by Word, all 16 links led to the correct caption pages.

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
<summary>Find all 17 commands by task</summary>

| Task | Commands |
| --- | --- |
| List writable properties, read-only settings and detected effects | `capabilities` |
| Check the TOC, pictures, tables and source notes | `finish` |
| Inspect structure and learn rules | `inspect` · `learn` |
| List, revise and compare profiles | `list` · `revise` · `diff` |
| Audit a file or edit and recheck a copy | `audit` · `apply` |
| Fill slots and insert editable equations | `fill` · `math` |
| Convert trusted legacy DOC files and export proofs with Word on Windows | `convert` · `render` |
| Inspect one PDF or compare two | `scan` · `compare` |
| Verify a DOCX/PDF folder or compare two renderers | `verify-pair` · `compat` |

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

**Beta 4 verification.** Windows with Python 3.11 passed 308 tests. WSL Ubuntu 22.04 with Python 3.12 passed 306 and skipped two requiring an Office conversion stylesheet. Additional three-pass trials covered a 60-entry, three-level TOC, 80 data rows across four pages, creation from an empty contents page and indexes saved by Writer.

With the full dependencies installed, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Tests use synthetic files. Desktop Word verification is separate. See the [source archive checklist](RELEASE.md) and [MIT license](LICENSE). User files, fonts, Office resources and third-party dependencies are outside the source archive.
