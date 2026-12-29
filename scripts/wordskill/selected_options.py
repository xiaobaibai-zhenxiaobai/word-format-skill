"""Explicit paragraph, section and style selections. Never infer which style to rewrite."""
from collections import defaultdict
from copy import deepcopy
import re

from lxml import etree as ET

from . import attributes, layout
from .package import MAIN, W, parse, xml
from .roles import LOCKED
from .stylevalues import _ensure
from .styles import _bool

PARA = {"before_auto","after_auto","suppress_line_numbers"}
FLAGS = {"before_auto":"beforeAutospacing","after_auto":"afterAutospacing"}
GROUPS = {"paragraph_format":PARA,"section":{"page_vertical_align"},"style_id":{"style_no_proof"}}
KEYS = set().union(*GROUPS.values())
STYLES = "word/styles.xml"
ALIGN = ("top","center","bottom")
SPECIAL = {"ref","equation","inline"}
REFS = {W+k for k in ("basedOn","next","link","styleLink","numStyleLink","pStyle","rStyle","tblStyle")}


def valid(key,value):
    if key=="page_vertical_align":
        return value in ALIGN
    return key in KEYS and type(value) is bool


def identity(t):
    """Validate the destination independently of any optional confirmation list."""
    if set(t) in ({"style_id"},{"style_id","confirm_paragraphs"}):
        name=t["style_id"]
        ids=t.get("confirm_paragraphs")
        if (not isinstance(name,str) or not re.fullmatch(r"[\w-]{1,128}",name)
                or "confirm_paragraphs" in t and (not isinstance(ids,list) or not ids
                or any(type(i) is not int or i<1 for i in ids) or ids!=sorted(set(ids)))):
            raise ValueError("样式或影响范围无效 / Invalid style selection")
        return ("style_id",name)
    if len(t)!=1 or next(iter(t)) not in ("section","paragraph_format"):
        raise ValueError("选区无效 / Invalid target")
    key,value=next(iter(t.items()))
    if type(value) is not int or value<1:
        raise ValueError("目标序号无效 / Invalid index")
    return key,value


def _flag(n):
    return (attributes.flag(n) if not len(n) and not set(n.attrib)-{W+"val"} else None)


def _editable(p,role,scope):
    return (p not in scope.protected and role not in LOCKED and role not in SPECIAL
            and not scope.styles.incomplete(p)
            and any(t.text and t.text.strip() for t in p.iter(W+"t"))
            and len(p.findall(W+"pPr"))<=1
            and all(n.tag in (W+"pPr",W+"r",W+"proofErr") for n in p)
            and next(p.iter(*(W+k for k in ("sectPr","pPrChange","framePr","drawing","pict",
                                               "object","fldChar","instrText","rPrChange"))),None) is None)


def _paragraph(scope,t):
    number=t["paragraph_format"]
    if number>len(scope.rows):
        raise ValueError("段号越界 / Paragraph out of range")
    _,p,role,_=scope.rows[number-1]
    if not _editable(p,role,scope):
        return {},PARA.copy(),{},None
    origins={k:["default"] for k in PARA}
    values=dict.fromkeys(PARA,False)
    bad=set()
    layers=[("docDefaults",scope.styles.default_pp)]
    layers.extend(("paragraph",sty.find(W+"pPr")) for _,sty in reversed(scope.styles._paragraph_styles(p)))
    layers.append(("direct",p.find(W+"pPr")))
    for label,pr in layers:
        if pr is None:
            continue
        for k,attr in FLAGS.items():
            spacing=pr.findall(W+"spacing")
            if len(spacing)>1 or spacing and len(spacing[0]):
                bad.add(k)
            if spacing and W+attr in spacing[0].attrib:
                state=_bool(spacing[0].get(W+attr))
                if state is None:
                    bad.add(k)
                else:
                    values[k],origins[k]=state,[label]
        suppression=pr.findall(W+"suppressLineNumbers")
        if suppression:
            key="suppress_line_numbers"
            value=_flag(suppression[0])
            if len(suppression)>1 or value is None:
                bad.add(key)
            else:
                values[key],origins[key]=value,[label]
    sec=scope.paragraph_sections.get(p)
    line=sec.findall(W+"lnNumType") if sec is not None else []
    count=line[0].get(W+"countBy","") if len(line)==1 else ""
    if not re.fullmatch("[1-9][0-9]{0,4}",count) or int(count)>32767:
        bad.add("suppress_line_numbers")
    return values,bad,origins,p


def horizontal_section(section):
    """True only for an ordinary section with no direction ambiguity."""
    if next(section.iter(W+"sectPrChange",W+"bidi"),None) is not None:
        return False
    dirs=list(section.iter(W+"textDirection"))
    return not dirs or (len(dirs)==1 and dirs[0].getparent() is section and not len(dirs[0])
                        and dict(dirs[0].attrib)=={W+"val":"lrTb"})


def _section(scope,t,*,audit_only=False):
    idx=t["section"]-1
    if idx>=len(scope.sections):
        raise ValueError("节号越界 / Section out of range")
    sec=scope.sections[idx]
    # A shared physical page can make a vertical alignment affect another section.
    for j in (idx,idx+1):
        if j>=len(scope.sections):
            continue
        types=scope.sections[j].findall(W+"type")
        if len(types)>1 or (types and types[0].get(W+"val") not in ("nextPage","oddPage","evenPage")):
            return {},GROUPS["section"],{},None
    key="page_vertical_align"
    nodes=sec.findall(W+"vAlign")
    if (len(nodes)>1 or nodes and (len(nodes[0]) or set(nodes[0].attrib)!={W+"val"}
                                 or nodes[0].get(W+"val") not in ALIGN)
            or not horizontal_section(sec)
            or (not audit_only and sec.find(W+"textDirection") is not None)
            or any(a in scope.protected for a in sec.iterancestors())
            or any(c.get(W+"num","1")!="1" or len(c)>1 for c in sec.findall(W+"cols"))):
        return {},{key},{},None
    value=nodes[0].get(W+"val") if nodes else "top"
    origin=["direct" if nodes else "default"]
    if sec.find(W+"textDirection") is not None:
        origin.append("horizontal_section")
    return {key:value},set(),{key:origin},sec


def _style_element(styles,identifier):
    matches=[n for n in styles.findall(W+"style") if n.get(W+"styleId")==identifier]
    if (len(matches)!=1 or matches[0].get(W+"type") not in ("paragraph","character")
            or _bool(matches[0].get(W+"customStyle","0")) is not True
            or _bool(matches[0].get(W+"default","0")) is not False):
        raise ValueError("请指定单一自定义段落或字符样式 / Expected a custom paragraph or character style")
    return matches[0]


class Scope:
    def __init__(self,selection,parts):
        self.parts=parts
        self.styles=selection.styles
        self.rows=selection.rows
        self.protected=selection.protected
        self.root=selection.root
        self.sections=layout.sections(self.root)
        self.paragraph_sections={}
        self.style_doc=None
        self.usage={}
        self.style_changes=set()
        self.references=None
        current=None
        for block in reversed(self.root.find(W+"body")):
            if block.tag==W+"sectPr":
                current=block
            if block.tag==W+"p":
                mark=block.find(W+"pPr/"+W+"sectPr")
                if mark is not None:
                    current=mark
                self.paragraph_sections[block]=current

    def _index(self):
        # Only explicitly referenced styles in ordinary main-story paragraphs
        # are eligible. Stop on external uses, child styles or linked styles.
        self.style_doc=parse(self.parts[STYLES])
        refs=defaultdict(list)
        forbidden=set()
        for path,data in self.parts.items():
            if not (path.startswith("word/") and path.endswith(".xml")):
                continue
            if path==MAIN:
                tree=self.root
            elif path==STYLES:
                tree=self.style_doc
            else:
                if not any(x in data for x in (b"Style",b"style",b"basedOn",b"link",b"next",b"\x00")):
                    continue
                tree=parse(data)
            for n in tree.iter(*REFS):
                key=n.get(W+"val")
                if not key:
                    continue
                if path!=MAIN or n.tag not in (W+"pStyle",W+"rStyle"):
                    forbidden.add(key)
                else:
                    refs[key].append(n)
            if path!=STYLES:
                forbidden.update(n.get(W+"styleId") for n in tree.iter(W+"style"))
        self.references=refs
        self.forbidden=forbidden
        self.by_node={p:(i,role) for i,p,role,_ in self.rows}

    def _style(self,t):
        if STYLES not in self.parts:
            raise ValueError("无样式部件 / No styles part")
        if self.references is None:
            self._index()
        key=t["style_id"]
        sty=_style_element(self.style_doc,key)
        kind=sty.get(W+"type")
        blocked=key in self.forbidden or not self.references.get(key)
        if self.styles.default_rp is not None and self.styles.default_rp.find(W+"noProof") is not None:
            blocked=True
        if (len(sty.findall(W+"rPr"))>1 or
                next(sty.iter(W+"link",W+"basedOn",W+"rPrChange",W+"autoRedefine",
                              W+"vanish",W+"webHidden",W+"specVanish"),None) is not None):
            blocked=True
        affected=set()
        for ref in self.references[key]:
            pr=ref.getparent()
            if pr is None:
                blocked=True
                continue
            owner=pr.getparent()
            run=kind=="character"
            p=owner.getparent() if run and owner is not None else owner
            if (p not in self.by_node or ref.tag!=W+("rStyle" if run else "pStyle")
                    or pr.tag!=W+("rPr" if run else "pPr") or owner.tag!=W+("r" if run else "p")
                    or len(pr.findall(ref.tag))!=1):
                blocked=True
                continue
            i,role=self.by_node[p]
            affected.add(i)
            if run and any(parent.find(W+"rPr/"+W+"noProof") is not None
                           for _,parent in self.styles._paragraph_styles(p)):
                blocked=True
            if (not _editable(p,role,self)
                    or next(owner.iter(W+"noProof",W+"webHidden",W+"vanish",W+"specVanish"),None) is not None
                    or not run and next(owner.iter(W+"rStyle"),None) is not None):
                blocked=True
        self.usage[key]=sorted(affected)
        nodes=sty.findall(W+"rPr/"+W+"noProof")
        val=_flag(nodes[0]) if nodes else False
        prop="style_no_proof"
        if blocked or not affected or len(nodes)>1 or val is None:
            return {},{prop},{},None
        return {prop:val},set(),{prop:["direct" if nodes else "default"]},sty

    def inspect(self,t,*,audit_only=False):
        if "section" in t:
            return _section(self,t,audit_only=audit_only)
        if "paragraph_format" in t:
            return _paragraph(self,t)
        return self._style(t)

    def write(self,t,owner,changes):
        if "style_id" in t:
            name=t["style_id"]
            if t.get("confirm_paragraphs")!=self.usage[name]:
                raise ValueError("请先检查样式影响并确认全部段号 / Inspect and confirm all affected paragraphs")
            rp=owner.find(W+"rPr")
            if rp is None:
                # Style properties belong after metadata and paragraph properties.
                rp=ET.Element(W+"rPr")
                tail={W+k for k in ("tblPr","trPr","tcPr","tblStylePr")}
                owner.insert(next((i for i,n in enumerate(owner) if n.tag in tail),len(owner)),rp)
            _ensure(rp,"noProof").set(W+"val",str(int(changes["style_no_proof"])))
            self.style_changes.add(name)
        elif "section" in t:
            v=owner.find(W+"vAlign")
            if v is None:
                v=ET.Element(W+"vAlign")
                after={W+k for k in layout.ORDER[layout.ORDER.index("vAlign")+1:]}
                owner.insert(next((i for i,n in enumerate(owner) if n.tag in after),len(owner)),v)
            v.set(W+"val",changes["page_vertical_align"])
        else:
            pr=_ensure(owner,"pPr")
            for prop,value in changes.items():
                if prop in FLAGS:
                    _ensure(pr,"spacing").set(W+FLAGS[prop],str(int(value)))
                else:
                    _ensure(pr,"suppressLineNumbers").set(W+"val",str(int(value)))

    def output_styles(self):
        if not self.style_changes:
            return None
        before=parse(self.parts[STYLES])
        after=deepcopy(self.style_doc)
        for tree in (before,after):
            for identifier in self.style_changes:
                sty=_style_element(tree,identifier)
                rp=sty.find(W+"rPr")
                if rp is not None:
                    for n in rp.findall(W+"noProof"):
                        rp.remove(n)
                    _drop(sty,rp)
        if xml(before)!=xml(after):
            raise ValueError("非目标样式已改变 / Unexpected changes outside selected proofing flags")
        return xml(self.style_doc)


def _drop(parent,n):
    if not len(n) and not n.attrib and not n.text:
        parent.remove(n)


def omit(tree,selection,changes):
    """Normalize only the exact direct properties authorized on each side."""
    ps=tree.find(W+"body").findall(W+"p")
    secs=layout.sections(tree)
    for c in changes:
        t=selection[c["role"]]
        if "section" in t:
            section=secs[t["section"]-1]
            v=section.find(W+"vAlign")
            if v is not None:
                section.remove(v)
        if "paragraph_format" not in t:
            continue
        p=ps[t["paragraph_format"]-1]
        pr=p.find(W+"pPr")
        if pr is None:
            continue
        key=c["code"][6:]
        n=pr.find(W+("spacing" if key in FLAGS else "suppressLineNumbers"))
        if n is not None:
            if key in FLAGS:
                n.attrib.pop(W+FLAGS[key],None)
                _drop(pr,n)
            else:
                pr.remove(n)
        _drop(p,pr)

