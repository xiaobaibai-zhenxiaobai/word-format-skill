"""Generate synthetic DOCX probes or compare their exported PDFs. No Office automation."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sys
import tempfile

from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from wordskill import proof, storage
from wordskill.package import read_package, write_package
from wordskill.mathinput import insert_math

CASES = {
    "fraction": "<mfrac><mi>x</mi><mn>2</mn></mfrac>",
    "rad": "<msqrt><mi>x</mi></msqrt><mo>+</mo><mroot><mi>y</mi><mn>3</mn></mroot>",
    "scripts": "<msubsup><mi>x</mi><mi>i</mi><mn>2</mn></msubsup><mo>+</mo><msub><mi>y</mi><mn>0</mn></msub>",
    "nested": "<mfrac><mfrac><mi>x</mi><mn>2</mn></mfrac><msup><mi>z</mi><mn>3</mn></msup></mfrac>",
    "greek": "<mi>α</mi><mo>≤</mo><mi>β</mi><mo>×</mo><mn>3</mn>",
    "integral": "<msubsup><mo>∫</mo><mn>0</mn><mn>1</mn></msubsup><mi>x</mi><mi>dx</mi>",
}


def make(folder):
    with storage.fresh_dir(folder) as out, tempfile.TemporaryDirectory() as tmp:
        d = Document()
        d.add_paragraph("Sample calculation")
        slot = d.add_paragraph()
        d.save(out/"blank.docx")
        slot.add_run("{{eq}}")
        src, formula = Path(tmp)/"probe.docx", Path(tmp)/"test.mml"
        d.save(src)
        for name, expr in CASES.items():
            formula.write_text('<math xmlns="http://www.w3.org/1998/Math/MathML">'+expr+'</math>', encoding="utf-8")
            parts, root, _ = read_package(src)
            insert_math(parts, root, "{{eq}}", formula, engine="portable")
            write_package(out/(name+".docx"), parts, root)


def raster(path):
    with proof._pdf(path) as doc:
        if len(doc)!=1:
            raise ValueError("Expected one page per probe")
        with closing(doc[0]) as page:
            return proof._raster(page).min(axis=2) < 220


def check(folder):
    """Compare only these fixtures at identical export settings. Never infer math correctness."""
    import numpy as np
    baseline = raster(folder/"blank.pdf")
    row, col = np.where(baseline)
    if len(row)<20 or row.max()-row.min()>30:
        raise ValueError("Invalid blank control. Export the unmodified probe set together.")
    start, left = int(row.max())+1, max(0,int(col.min())-10)
    result = {}
    for name in CASES:
        page = raster(folder/(name+".pdf"))
        if page.shape!=baseline.shape:
            raise ValueError("Page size changed")
        extra = page & ~baseline
        # Writer can left-align a display that Word centers. Allow both
        # positions, but reject unrelated marks in margins or footers.
        right = page.shape[1]//2 + 85
        area = extra[start:start+115,left:right]
        count = int(area.sum())
        consistent = np.array_equal(page[:start],baseline[:start]) and count==int(extra.sum())
        result[name] = dict(extra_pixels=count, ink_detected=consistent and count>=8)
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("make","check"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.action=="make":
        make(args.folder)
    else:
        findings = check(args.folder)
        print(json.dumps(dict(probes=findings, manual_review_required=True), indent=2))
        sys.exit(0 if all(r["ink_detected"] for r in findings.values()) else 1)
