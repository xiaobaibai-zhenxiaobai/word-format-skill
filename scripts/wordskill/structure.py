"""Structural evidence without importing header text, identifiers or field contents."""
from collections import Counter
import re
from .package import W, M, parse
from .layout import sections


def enabled(node):
    return node is not None and node.get(W+"val","1").lower() not in ("0","false","off","no")


def profile_structure(parts,root):
    plan = {}
    samples = {"sections":[],"tables":[],"fields":{}}
    section_plan = {}
    for i,sec in enumerate(sections(root),1):
        num = sec.find(W+"pgNumType")
        props = {}
        if num is not None:
            fmt = num.get(W+"fmt")
            start = num.get(W+"start","")
            if fmt in ("decimal","lowerRoman","upperRoman","lowerLetter","upperLetter","chineseCounting"):
                props["page_format"] = fmt
            if start.isdecimal() and 0<=int(start)<=32767:
                props["start"] = int(start)
        if props:
            section_plan[str(i)] = props
        cols = sec.find(W+"cols")
        samples["sections"].append(dict(index=i,page_number=props,
            columns=cols.get(W+"num","1") if cols is not None else None,
            different_first=enabled(sec.find(W+"titlePg")),
            header_references=[e.get(W+"type") for e in sec.findall(W+"headerReference")],
            footer_references=[e.get(W+"type") for e in sec.findall(W+"footerReference")]))
    if section_plan:
        plan["sections"] = {"sections":section_plan}
    table_plan = {}
    for i,tbl in enumerate(root.find(W+"body").findall(W+"tbl"),1):
        rows = tbl.findall(W+"tr")
        headers = [enabled(r.find(W+"trPr/"+W+"tblHeader")) for r in rows]
        no_split = [enabled(r.find(W+"trPr/"+W+"cantSplit")) for r in rows]
        count = sum(headers)
        grid = tbl.find(W+"tblGrid")
        nested = tbl.find(".//"+W+"tbl") is not None
        samples["tables"].append(dict(index=i,rows=len(rows),header_rows=count,
                cant_split_rows=sum(no_split),nested=nested,
                grid_twips=[col.get(W+"w") for col in grid.findall(W+"gridCol")] if grid is not None else [],
                vertical_merge=tbl.find(".//"+W+"vMerge") is not None))
        selected = {}
        if count and count<len(rows) and all(headers[:count]):
            selected["headers"] = count
        if no_split and all(no_split):
            selected["cant_split"] = True
        if selected and not nested:
            table_plan[str(i)] = selected
    if table_plan:
        plan["tables"] = {"mode":"flags","tables":table_plan}
    for k, data in parts.items():
        if not re.fullmatch(r"word/(document|footer\d*|header\d*|footnotes|endnotes)\.xml",k):
            continue
        story = root if k=="word/document.xml" else parse(data)
        counts = Counter()
        for n in story.iter():
            if n.tag not in (W+"instrText",W+"fldSimple"):
                continue
            s = (n.text or "") if n.tag==W+"instrText" else n.get(W+"instr","")
            m = re.match(r"^\s*(PAGE|NUMPAGES|SECTIONPAGES|TOC|PAGEREF|STYLEREF|REF|SEQ|CITATION|BIBLIOGRAPHY)\b",s,re.I)
            if m:
                counts[m[1].upper()]+=1
        if counts:
            samples["fields"][k] = dict(counts)
    samples["math_objects"] = sum(1 for _ in root.iter(M+"oMath"))
    samples["suggested_native"] = plan
    return samples
