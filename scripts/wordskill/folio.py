"""Cross-check visible leader rows against body titles and printed folios.
Keep text in memory only. Never infer document folios from a bare PDF.
"""
from collections import Counter, defaultdict
import re
from .report import record

DOT=re.compile(r"(.+?)[.．·…․]{3,}([0-9]{1,6}|[ivxlcdm]{1,10})$",re.I)
FOLIO=re.compile(r"[-–—]?(?:第)?(\d{1,6})(?:页)?[-–—]?")


def clean(s):
    return "".join(s.split())


def read_page(tp,box):
    l,b,r,t=box
    h=t-b
    # Include the outer margins in the folio search, which visual
    # overlap checks deliberately omit. Keep running heads out of titles.
    top=tp.get_text_bounded(l,t-.085*h,r,t)
    bottom=tp.get_text_bounded(l,b,r,b+.09*h)
    labels=[int(m[1]) for line in (top+"\n"+bottom).splitlines()
            if (m:=FOLIO.fullmatch(clean(line)))]
    return dict(labels=labels,
                body=[clean(s) for s in tp.get_text_bounded(l,b+.09*h,r,t-.107*h).splitlines() if s.strip()])


def bind(state,parts,root,rows):
    from .package import W
    from .roles import text
    from .styles import Styles
    styles=Styles(parts)
    heads=[clean(text(p)) for _,p,role,_ in rows
           if role not in ("toc","toc-title") and styles.level(p) in (1,2,3) and text(p)]
    from . import toc
    lines=state.get("toc_lines",[])
    state["toc_origin"]="native" if lines else "none"
    state.pop("static_lines",None)
    # Static rows do not supply a Word index. Use them solely as expected
    # labels for an independent PDF readback, never as refreshed field values.
    if not lines and toc._field_state(root)==(0,False):
        entries=toc.entry_paragraphs(root,rows)
        if entries and all(a.getnext() is b for a,b in zip(entries,entries[1:])):
            lines=[]
            for p in entries:
                raw=toc._entry_text(p)
                title,tab,folio=raw.rpartition("\t")
                if not tab:
                    dotted=DOT.fullmatch(clean(raw))
                    if not dotted:
                        lines=[]
                        break
                    title,folio=dotted.groups()
                if not title.strip() or not re.fullmatch(r"[0-9]{1,6}|[ivxlcdm]{1,10}",folio,re.I):
                    lines=[]
                    break
                lines.append(title+"\t"+folio)
            if lines:
                state["toc_origin"]="static"
                state["static_lines"]=lines
    labels=[clean(line.rpartition("\t")[0]) for line in lines]
    # A missing, extra, reordered or generated heading makes a match ambiguous.
    state["targets"]=set(heads) if heads==labels else set()
    sections=list(root.iter(W+"sectPr"))
    fmt=sections[0].find(W+"pgNumType") if len(sections)==1 else None
    decimal=fmt is None or (fmt.get(W+"fmt","decimal")=="decimal" and
                           fmt.get(W+"start","1")=="1" and fmt.get(W+"chapStyle") is None)
    state["physical_numbering"]=(len(sections)==1 and decimal
              and not any(s.tag in (W+"footerReference",W+"headerReference") for s in sections[0]))


class Contents:
    def __init__(self,state=None):
        self.state=state
        self.entries=[]
        self.labels={}
        self.hits=defaultdict(list)
        self.title=False

    def add(self,n,data):
        info=data.get("contents",{})
        self.labels[n]=info.get("labels",[])
        for line in data.get("raw_lines",[]):
            if line.casefold() in {"目录","目錄","contents","tableofcontents"}:
                self.title=True
            match=DOT.fullmatch(line)
            if match:
                self.entries.append((n,match[1],match[2]))
        if self.state is not None:
            for line in info.get("body",[]):
                if line in self.state.get("targets",set()):
                    self.hits[line].append(n)

    def findings(self):
        expected=[] if self.state is None else (self.state.get("toc_lines") or self.state.get("static_lines",[]))
        if not self.title and not self.entries and not expected:
            return []
        location="目录"
        page=self.entries[0][0] if self.entries else 1
        if not expected:
            return [dict(record("visual-qa","TOC.pages",location,"未实测",len(self.entries),
                        "DOCX + proof","仅凭 PDF 不能核实目录目标页，请用原稿和渲染校样逐条核验。"),page=page)]
        rows=[]
        titles=Counter(clean(s.rpartition("\t")[0]) for s in expected)
        coherent=len(expected)==len(self.entries)
        for i,line in enumerate(expected):
            heading,tab,cached=line.rpartition("\t")
            key=clean(heading)
            match=self.entries[i] if coherent else None
            hits=self.hits.get(key,[])
            physical=hits[0] if len(hits)==1 else None
            labels=self.labels.get(physical,[])
            number=None
            evidence="unknown"
            if len(labels)==1:
                number=labels[0]
                evidence="printed"
            elif physical and not labels and self.state.get("physical_numbering") and not any(self.labels.values()):
                number=physical
                evidence="physical"
            status="unverified"
            if (match and tab and match[1]==key and titles[key]==1 and cached.isdecimal()
                    and match[2].isdecimal() and len(hits)==1 and number is not None
                    and key in self.state.get("targets",set())):
                status="verified" if match[2]==cached and int(cached)==number else "mismatch"
            rows.append(dict(index=i+1,toc_page=match[0] if match else None,physical_page=physical,
                             label=match[2] if match else None,number=number,basis=evidence,status=status))
        self.state["verification"]=rows
        counts=dict(total=len(rows),verified=0,unverified=0,mismatch=0)
        counts.update(Counter(row["status"] for row in rows))
        status="不符合" if counts["mismatch"] else "未实测" if counts["unverified"] else "通过"
        return [dict(record("visual-qa","TOC.pages",location,status,counts,len(rows),
               "按序核对目录、正文标题和印刷页码。无重编号的单节无页码稿使用物理页，歧义项保留未实测。"),page=page)]
