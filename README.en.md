# Word Format Skill

**Learn the layout of a Word template, edit as little as one character, and deliver an editable DOCX with a matching PDF proof.**

[中文](README.md)　·　**[Download v0.1.1 ZIP](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1.zip)**　·　[SHA-256](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/SHA256SUMS.txt)　·　[Installation](INSTALL.en.md)　·　[Changelog](CHANGELOG.md)

Start with a DOCX or DOTX example. See where your draft differs, choose the changes and inspect the result. Turn just the 2 in H2O into a subscript, or handle a thesis with numbered headings, separate page sequences, captions, equations, continued tables and linked citations. The tool writes a new copy and reopens it for inspection. Use it locally from the command line or as a Codex skill.

| What are you working on? | Start here |
| --- | --- |
| A paper or business report with a required template | [Learn and audit](#try-the-complete-workflow) · [Style inheritance and conflicts](references/styles.md) |
| One phrase, paragraph, table or section | [Named selections](references/focus.md) · [Six more controls](references/advanced.md) · [Property inventory](references/coverage.md) |
| A long document with numbered figures and references | [Six native Word operations](#six-native-word-operations) · [Before and after](#before-and-after) |
| A submission, printout or mobile reading copy | [Check TOC page numbers](#can-a-perfectly-aligned-contents-page-still-be-wrong) · [Deliver a matched pair](#deliver-a-docx-and-its-pdf-proof) · [Compare renderers](references/pairs.md) |

**v0.1.1 stable**　[Release notes](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.1) · 65 writable rule keys covering 67 Word properties · 17 commands · Chinese and English HTML and JSON reports · [MIT](LICENSE)

## When Table 1 becomes Table 1-1, what happens to the sentence that cites it?

**v0.1.1 matches the original number to its target before it edits the text.** After you confirm the chapter, captions and scope, an unambiguous reference can become a native Word `REF` field. Follow the link in Word to check its destination. Review duplicate labels, missing targets and abbreviated references first.

| Original text | What happens after renumbering |
| --- | --- |
| “See Table 1.” and “Table 1 Costs” | The caption becomes “Table 1-1 Costs” and the sentence reads “See Table 1-1.” Only the reference number changes. |
| “Table 1 shows the results.” immediately above a caption | The sentence remains prose. The real caption receives the first number. |
| An equation range followed by a separate reference | Both ends of the range stay intact for review. A separate reference with a unique target can still update. |
| Oversized symbols in code or bold digits inside a sentence | The tool checks line height and indentation and preserves code layout and separable emphasis. |

- **Confirm scope first.** `inspect` writes `guidance.json` with suggested headings, front matter, body samples and objects for each native operation. It omits paragraph text and flags missing body samples. Approve mappings, page layout and native operations separately.
- **Check the handoff.** `finish` flags supported unbound references, prose numbered as captions and unresolved findings for the same edited file. `verify-pair` separates file integrity from reference alerts. Proofs that still need review carry a draft notice.
- **Check the actual pages.** Use `--fix-images` for clipping caused by an exact line height and `--fit-images` to shrink eligible oversized inline pictures proportionally. Verify individual page labels in a simple static contents list. Inspect wrapped numbers, pictures and tables in the proof.

[Run the tool](INSTALL.en.md) · [Native numbering](references/native.md) · [Proof checks](references/delivery.md) · [Optional 11-case review kit](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/download/v0.1.1/word-format-skill-v0.1.1-regression-only.zip) · [Checksums and instructions](RELEASE.md)

## Edit only the selected text

These excerpts come from desktop Word exports of the same synthetic materials list. Look at the last line. The double underline changes from black to green and keeps both strokes. The exponent in m² and the subscript in H₂O are editable Word formatting.

![Eight edits in Word, from single and double strikethrough through superscript, subscript, all caps, small caps, shading and underline color.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/main/docs/showcase/selection-en.png)

The sample and draft can have different paragraph positions. Run `inspect` on each file, give corresponding locations the same name and use `--focus` to learn, audit or apply the rules. Each map is tied to the document digest. Use the new `formatted.docx` with its own `result-focus.json` after an edit. Review mixed formatting, fields, bookmarks and comments that span paragraphs.

| Scope | What you can change |
| --- | --- |
| 8 character effects | Single or double strikethrough, superscript or subscript, all caps or small caps, solid shading and underline color on plain text |
| 10 table settings | Four default padding edges, four overrides for a physical cell, repeating header row count and page breaks within rows. Preserve the distinction between inherited padding and an explicit zero. |
| 6 additional controls | Character borders, automatic spacing before and after, suppression of line numbers for a paragraph, section vertical alignment and proofing exclusions for a custom style. Confirm every use of a shared style before changing it. |

These 24 properties use 21 selection parameters. Three pairs of character effects are mutually exclusive. Two row settings use native table operations. The other groups have 34 style keys and 10 page keys. Run `python scripts/main.py capabilities` and look up `word_properties` for the mapping and scope. [How coverage is counted](#what-can-the-tool-change-and-verify)

### Try three passes on sample files

[Install the full requirements](INSTALL.en.md) and run these commands in the project directory with the virtual environment's Python. The first creates a sample, a draft and a separate selection map for each. The second independently exercises the extra six settings and a reset.

~~~sh
python examples/focus_demo.py demo-selection
python tools/check_extended.py --out trial-structure
~~~

The [18-property walkthrough](references/focus.md) covers inspection, learning, editing and a second audit. The first audit should find 18 differences. On both Windows Word and Linux Writer, the edit counts were **18 → 0 → 0** across three successive passes, **6 → 0 → 0** for the extra settings and **24 → 0 → 0** for the combined sample. Check pagination even after the edit count reaches zero.

## Deliver a DOCX and its PDF proof

Run `finish --deliver` on a trusted document. Both examples start from **byte-identical copies** of `final.docx`. For one renderer, run just its two commands. Choose a fresh output folder each time. Use desktop Word on Windows or LibreOffice Writer with a matching Python UNO bridge on Linux.

~~~sh
# Windows + desktop Word
python scripts/main.py finish final.docx --deliver --render --trusted --renderer word --strict --out word-proof
python scripts/main.py verify-pair word-proof --strict

# Linux + LibreOffice Writer + Python UNO
python scripts/main.py finish final.docx --deliver --render --trusted --renderer libreoffice --strict --out writer-proof
python scripts/main.py verify-pair writer-proof --strict
~~~

Bring the two complete folders together and run `python scripts/main.py compat word-proof writer-proof --strict --out comparison`. Inspect pagination, text positions, fonts, TOC entries, table headers and source notes. If you have only two PDFs, use `compare`.

- **For readers**　`formatted.docx` stays editable. Review `proof.pdf` in the target layout before sharing it for mobile reading or printing.
- **For reviewers**　Search `report.en.html` or `report.html` offline. Use `pagination.json` for page evidence and `compatibility.json` for risks and untested environments.
- **For automation**　`verify-pair` checks 10 files and their linked records against `delivery.json`. Missing, replaced or additional document files can invalidate the pair. `integrity=verified` confirms consistency. A verdict of `draft_review_required` still needs a review. Read the report if strict mode exits with 2. Regenerate the pair after any Word edit.

[Manifest and exit codes](references/pairs.md) · [Layout checks and repair switches](references/delivery.md) · [Known issues](KNOWN_ISSUES.md)

## Does the text really point to Table 2-1?

This two-chapter sample has two tables and two equations per chapter. On the left, Writer pulled Chinese heading text into a reference and kept counting from the previous chapter. On the right, new sequences count separately by chapter and object type. The text now refers to Table 2-1 and Equation (2-1).

![Writer shows heading text followed by 3 with legacy fields. New fields show 2-1 in both references.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/main/docs/showcase/chapter-en.png)

For a heading such as `Chapter 1:`, a new linked counter keeps the colon in the heading text. This prevents Writer from displaying “Table 1:-1” in place of “Table 1-1”. Existing fields stay in place. `QA.native_numbers` compares bookmarks and REF fields with the values read from the editor. Recheck older lists on a copy made before renumbering. When using a [fixed chapter prefix](references/native.md), review `QA.fixed_chapter` if chapters move.

## Can a perfectly aligned contents page still be wrong?

All 16 entries in this five-page example originally pointed to page 1. The headings were on pages 2–5. In the Beta 4 trial, the tool refreshed the index in LibreOffice on Linux and matched every entry to the body. These images are excerpts from the actual PDF exports.

| Direct export with stale labels | Refreshed and checked against the body |
| --- | --- |
| [![All 16 entries point to page 1](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-before.png)](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-before.png) | [![The same entries now point to pages 2 through 5](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-after.png)](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/blob/main/docs/showcase/toc-after.png) |

## From a template to a checked DOCX and PDF

- **Native tables of contents.** Create a Word field from a confirmed contents title and outline levels 1–3, or convert a simple static list that matches the headings. Align page numbers independently of heading indents. Read index entries inside content controls saved by LibreOffice without shifting paragraph IDs.
- **Pictures and source notes.** Find standalone inline pictures clipped by exact line spacing. Change the line height to a minimum while preserving image dimensions. Check where figures, captions, table endings and adjacent source notes actually land.
- **Short and long tables.** Keep selected short tables together where space allows. Configure repeating headers, protect rows and split continued tables at reviewed positions. Check the page range of each measured table in the proof.
- **Complex templates.** Trace style inheritance and separate cover forms, signature blocks and assessment sheets from data tables. For consistent numeric outlines, `inspect` can propose a file-bound `suggested-map.json`. Review it before passing `--map`. Missing body samples stay visible and bibliography styling stops at recognized appendix headings.
- **Page-level evidence.** `TOC.native` checks the field. `TOC.refresh` compares titles and cached labels after the index update. `TOC.pages` matches entries to body headings and printed numbers in the PDF. See `pagination.json` for the evidence, physical pages and file digests. A PDF scan alone cannot establish destinations.

**One real report over three passes.** Windows Word produced 33 pages and Linux Writer produced 34. Both matched **46 of 46** entries to their own refreshed layouts and recorded **54 → 0 → 0** changes. When both rendered one identical Word copy, three printed target labels changed. Refresh and proof in the final application. Check the warnings for whitespace, split covers and blank pages.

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

![The left-aligned equation and typed number become a centered Word equation with a right-aligned label matching Eq. (1.1) in the text.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/main/docs/showcase/equation-en.png)

### Continued tables

Page 2 ends at S05. After confirming the break at S06 in the proof, we split the table there. Page 3 now starts with “Table 1.1 (continued)” and all four column headings. All ten data rows are preserved.

![The same table across pages 2 and 3, first with unlabeled data on page 3, then with a continuation label, repeated column headings and three-line styling.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/main/docs/showcase/table-en.png)

### Citation links

*Grid Sampling* is cited first, so it moves from entry 2 to entry 1. Typed numbers become linked superscripts. In Word for Windows, Ctrl-click the superscript to jump to its bibliography entry. The arrow shows the first link’s destination.

![The first citation changes from a typed 2 to a superscript 1. The arrow points to Grid Sampling in its new position at the top of the bibliography.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/main/docs/showcase/references-en.png)

### Bilingual reports

These excerpts come from the [Book exchange demo](#try-the-complete-workflow). The audit found 11 mismatches. After editing, all 28 checks passed in scope. Search for `style.size_pt` in both reports to see the heading change from 12 to 16 pt and the body text from 10 to 12 pt. Each run produces both language versions.

![The English audit shows two font-size mismatches. The Chinese recheck shows the heading and body text at their target sizes and 28 checks passed.](https://raw.githubusercontent.com/xiaobaibai-zhenxiaobai/word-format-skill/main/docs/showcase/reports-en.png)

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

> Change only the selected phrase and the specified table cell. Let me confirm the targets first. Save a new copy, generate a PDF from the trusted file and list any unverified page numbers and manual checks.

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

**v0.1.1 validation.** Windows passed all 453 tests. On Ubuntu in WSL, 451 passed and two required a local Office equation stylesheet. Both passed in a separate run with the installed stylesheet. The ZIP does not contain this file.

| Check | Observations |
| --- | --- |
| Three passes | 27 cases per engine in desktop Word and Linux Writer produced 162 proofs and 570 pages. Passes two and three made no further edits and kept the first DOCX byte for byte within each case and engine. One-time operations such as table splits ran on the first pass only. |
| Identical DOCX on both engines | The editors agreed on 74 numbering targets and 70 in-text references. Page counts differed in four cases. One compatibility check passed in scope, 22 required review and four failed. These cases include deliberate edge conditions and variants of the same manuscript. |
| 24 property targets | All matched in the direct output and after a Word resave. Writer 24.2 changed the default left cell margin and proofing flag of a custom style when saving as DOCX. The untouched control template showed the same two changes. |

The counts include complete three-pass groups. Two Word startup failures and two resource pauses interrupted the Windows batches. Affected cases restarted from their original inputs. A real manuscript retained a read-only grid mismatch. Review each document before delivery.

Phones, WeChat, WPS and macOS were not tested. The same DOCX can paginate differently or shift section alignment and line numbers across applications. Review it in the target application. [Known issues](KNOWN_ISSUES.md)

The verified ZIP retains its build-time wording, including “Local candidate, unpublished”. Use the [release page](https://github.com/xiaobaibai-zhenxiaobai/word-format-skill/releases/tag/v0.1.1) and the current installation guide on main. To reproduce the ZIP byte for byte, build from the `v0.1.1` tag with the same compression runtime.

With the full dependencies installed, run `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Tests use synthetic files. Desktop Word verification is separate. See the [source archive checklist](RELEASE.md) and [MIT license](LICENSE). User files, fonts, Office resources and third-party dependencies are outside the source archive.
