"""Scoped, opt-in delivery checks. Physical evidence requires a trusted renderer."""
from pathlib import Path
import re
from lxml import etree as ET
from .package import W, MAIN, parse, blockers, read_package, write_package, sha, xml
from .review import WP
from .roles import text, classify
from .styles import Styles
from . import storage, report, toc

SOURCE=re.compile(r"^\s*(?:(?:资料|数据|图片|图表|材料)?来源|(?:data\s+)?sources?)\s*[:：]",re.I)
FIGURE=re.compile(r"^(?:图|fig(?:ure)?\.?)\s*[0-9一二三四五六七八九十]",re.I)


def image_risk(p,styles):
    inline=list(p.iter(WP+"inline"))
    if not inline:
        return None
    info=styles.sample(p)
    if info.get("line_rule")!="exact":
        return None
    heights=[]
    for item in inline:
        size=item.find(WP+"extent")
        value=size.get("cy","") if size is not None else ""
        if value.isdigit() and len(value)<16:
            heights.append(int(value)/12700)
    line=info.get("line_pt")
    if line and heights and max(heights)>line+.1:
        return {"height_pt":round(max(heights),2),"line_pt":line}


def _property(p,name):
    pp=p.find(W+"pPr")
    if pp is None:
        pp=ET.Element(W+"pPr")
        p.insert(0,pp)
    node=pp.find(W+name)
    if node is None:
        node=ET.Element(W+name)
        order="pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing".split()
        earlier={W+k for k in order[:order.index(name)]}
        pp.insert(next((i for i,e in enumerate(pp) if e.tag not in earlier),len(pp)),node)
    return node


def _keep(p):
    n=_property(p,"keepNext")
    n.set(W+"val","1")


def _kept(p,styles):
    for pp in styles.paragraph_properties(p):
        if pp is not None and (e:=pp.find(W+"keepNext")) is not None:
            return e.get(W+"val","1") not in ("off","0","false")
    return False


def _simple_image(p):
    return (not text(p) and len(list(p.iter(WP+"inline")))==1
            and not any(True for _ in p.iter(WP+"anchor",W+"fldChar",W+"object",W+"sdt",W+"br",
                                              W+"hyperlink",W+"sectPr",W+"instrText",W+"fldSimple"))
            and p.find(".//"+WP+"inline//{http://schemas.openxmlformats.org/drawingml/2006/picture}pic") is not None)


def _pairs(root):
    """Only direct, consecutive blocks qualify. Never guess across a break or nested table."""
    body=root.find(W+"body")
    for no,p in enumerate(body.findall(W+"p"),1):
        if not SOURCE.match(text(p)):
            continue
        prev=p.getprevious()
        if prev is not None and prev.tag==W+"tbl":
            yield no,p,prev,"table"
        elif prev is not None and prev.tag==W+"p":
            image=prev.getprevious() if FIGURE.match(text(prev)) else prev
            if image is not None and image.tag==W+"p" and image.find(".//"+WP+"inline") is not None:
                yield no,p,image,"figure"
                continue
            yield no,p,None,"unknown"
        else:
            yield no,p,None,"unknown"


def _targets(obj,src,kind):
    if kind=="table":
        rows=obj.findall(W+"tr")
        if not rows or len(list(obj.iter(W+"tbl")))>1 or any(
                True for _ in obj.iter(W+"vMerge",W+"hMerge",W+"gridSpan",W+"tblpPr",W+"sdt",W+"trHeight")):
            return []
        cells=rows[-1].findall(W+"tc")
        if not cells or any(len(c.findall(W+"p"))!=1 for c in cells):
            return []
        return [c.find(W+"p") for c in cells]
    if kind=="figure" and _simple_image(obj):
        return [obj] if obj.getnext() is src else [obj,obj.getnext()]
    return []


def _unsafe(p):
    return (any(True for _ in p.iter(W+"sectPr",W+"br",W+"fldSimple",W+"fldChar",W+"sdt",
                                      W+"pageBreakBefore",W+"instrText",W+"pPrChange"))
            or p.find(".//"+W+"numPr") is not None)


def _keep_tables(root,styles,spec):
    """Explicitly selected, short rectangular tables only. Never set a guessed header."""
    if not spec:
        return []
    tables=root.find(W+"body").findall(W+"tbl")
    if not re.fullmatch(r"[1-9]\d{0,5}(?:,[1-9]\d{0,5})*",spec):
        raise ValueError("Expected comma-separated table numbers.")
    wanted=set(map(int,spec.split(",")))
    if max(wanted)>len(tables) or len(tables)!=len(list(root.iter(W+"tbl"))):
        raise ValueError("Table numbers are out of range or ambiguous.")
    changes=[]
    for i in sorted(wanted):
        table=tables[i-1]
        rows=table.findall(W+"tr")
        cells=[row.findall(W+"tc") for row in rows]
        if (not _targets(table,None,"table") or not 2<=len(rows)<=20 or
                len(set(map(len,cells)))!=1 or any(len(c.findall(W+"p"))!=1 for row in cells for c in row)
                or any(True for _ in table.iter(W+"drawing",W+"object",W+"pict",W+"fldSimple",W+"fldChar"))):
            raise ValueError("Only simple, short rectangular tables can be kept together.")
        ps=[c.find(W+"p") for row in cells[:-1] for c in row]
        if any(_unsafe(p) or styles.incomplete(p) for p in table.iter(W+"p")):
            raise ValueError("Check breaks, fields and table styles first.")
        pending=[p for p in ps if not _kept(p,styles)]
        if pending:
            for p in pending:
                _keep(p)
            changes.append(report.record("tables","TBL.keep",f"第 {i} 张表","已修复",len(pending),"keepNext",
                                         "仅给选定短表的非末行添加与下段同页，分页仍需实测。"))
    return changes


def _fix(parts,root,args):
    changes=[]
    styles=Styles(parts)
    rows,_=classify(root,styles)
    changes.extend(_keep_tables(root,styles,args.keep_tables))
    if getattr(args,"fit_images",False):
        from .fitting import fit
        changes.extend(fit(root,rows,styles))
    if args.fix_images:
        for i,p,role,_ in rows:
            risk=image_risk(p,styles)
            if risk and role=="image" and _simple_image(p) and not styles.incomplete(p):
                spacing=_property(p,"spacing")
                spacing.set(W+"lineRule","atLeast")
                spacing.set(W+"line",str(round(risk["line_pt"]*20)))
                changes.append(report.record("review","IMG.line",f"段 {i}","已修复",risk,"atLeast",
                                             "仅将独立图片段落的固定行距改为最小值。"))
    if args.bind_sources:
        for i,src,obj,kind in _pairs(root):
            targets=_targets(obj,src,kind)
            if not targets or any(_unsafe(p) or styles.incomplete(p) for p in [src,*targets]):
                continue
            pending=[p for p in targets if not _kept(p,styles)]
            if pending:
                for p in pending:
                    _keep(p)
                changes.append(report.record("review","SRC.keep",f"段 {i}","已修复",kind,len(pending),
                                             "将简单表尾或图片、图题与紧邻的来源保持在一起。"))
    if args.insert_toc_after is not None:
        n=toc.insert(root,rows,styles,args.insert_toc_after,args.toc_right_cm)
        rows,_=classify(root,styles)
        if sum(role=="toc" for _,_,role,_ in rows)!=n:
            raise ValueError("Unable to isolate generated entries.")
        changes.append(report.record("review","TOC.insert","目录","已修复",0,n,"已按标题生成目录条目。"))
    _,tchanges=toc.analyze(root,rows,styles,align=args.align_toc,native=args.native_toc,right_cm=args.toc_right_cm)
    if any(r["code"]=="TOC.native" for r in tchanges):
        added=toc.install_styles(parts,rows,styles)
        if added:
            changes.append(report.record("review","TOC.styles","目录","已修复",added,"Word",
                                         "已为缺失的目录层级补充样式，保留原有定义。"))
    return changes+tchanges


def _anchors(root):
    """Add nonprinting position markers to the worker's throwaway copy only."""
    used={n.get(W+"name","").lower() for n in root.iter(W+"bookmarkStart")}
    ids={n.get(W+"id") for n in root.iter(W+"bookmarkStart",W+"bookmarkEnd")}
    counter=0
    bindings=[]
    for i,source,obj,kind in _pairs(root):
        if kind=="unknown":
            continue
        start=obj
        if kind=="table":
            ps=list(obj.iter(W+"p"))
            if not ps:
                continue
            start=ps[-1]
        names=[]
        for p,at_end in ((start,True),(source,False)):
            counter+=1
            while str(counter) in ids or ("wfsproof"+str(counter)) in used:
                counter+=1
            name="WfsProof"+str(counter)
            pos=len(p) if at_end else int(p.find(W+"pPr") is not None)
            p.insert(pos,ET.Element(W+"bookmarkStart",{W+"id":str(counter),W+"name":name}))
            p.insert(pos+1,ET.Element(W+"bookmarkEnd",{W+"id":str(counter)}))
            names.append(name)
        bindings.append(dict(paragraph=i,kind=kind,anchor=names[0],source=names[1]))
    return bindings


def source_checks(root,positions=None):
    results=[]
    for i,src,obj,kind in _pairs(root):
        key=f"段 {i}"
        if kind=="unknown":
            results.append(report.record("review","SRC.context",key,"待复核","?","figure/table",
                                         "未可靠匹配相邻的图表和来源，请确认归属。"))
            continue
        pair=(positions or {}).get(i)
        if not pair or min(pair)<1:
            results.append(report.record("review","SRC.pages",key,"未实测",kind,"Word",
                                         "请在实际校样中核对图表与资料来源是否同页。"))
        else:
            results.append(report.record("review","SRC.pages",key,"通过" if pair[0]==pair[1] else "不符合",
                                         {"kind":kind,"object_page":pair[0],"source_page":pair[1]},
                                         "same page","按图像或表尾和来源首字的物理页核对。"))
    return results


def _check_copy(original,parts,root,initial,allow_labels,insert_after=None):
    stylefile="word/styles.xml"
    if original.get(stylefile)!=parts.get(stylefile):
        before,after=(parse(pkg[stylefile]) for pkg in (original,parts))
        additions=list(after)[len(before):]
        if not additions or any(s.tag!=W+"style" or s.get(W+"styleId") not in ("TOC1","TOC2","TOC3")
                                for s in additions):
            raise ValueError("Unexpected style change.")
        for s in additions:
            after.remove(s)
        if xml(after)!=xml(before):
            raise ValueError("Existing styles changed.")
    if set(original)!=set(parts) or any(parts[n]!=original[n] for n in parts if n not in (MAIN,stylefile)):
        raise ValueError("Unexpected change to a related part.")
    def visible(r):
        return [n.text or "" for n in r.iter(W+"t")]
    original_text=visible(initial)
    if insert_after is not None:
        from copy import deepcopy
        content=deepcopy(root)
        ps=content.find(W+"body").findall(W+"p")
        count=len(ps)-len(initial.find(W+"body").findall(W+"p"))
        if count<1:
            raise ValueError("No TOC was inserted.")
        for p in ps[insert_after:insert_after+count]:
            p.getparent().remove(p)
        edited_text=visible(content)
    else:
        edited_text=visible(root)
    if (len(original_text)!=len(edited_text) or
        any(a!=b and not (allow_labels and a.isdecimal() and b.isdecimal())
            for a,b in zip(original_text,edited_text))):
        raise ValueError("Unexpected text changes.")


def run(args):
    from . import proof
    from .review import review
    import tempfile
    from shutil import copyfile
    deliver=getattr(args,"deliver",False)
    required_fonts=getattr(args,"expect_font",[])
    if required_fonts and (not args.render or any(not proof._font_key(n) for n in required_fonts)):
        raise ValueError("--expect-font requires a nonempty PDF font name and --render.")
    if deliver and not (args.render and args.trusted):
        raise ValueError("--deliver requires --render --trusted on a trusted local copy.")
    if args.toc_right_cm is not None and (not args.align_toc or not 0<args.toc_right_cm<=55):
        raise ValueError("Use --align-toc with a valid --toc-right-cm.")
    if args.insert_toc_after is not None and not (args.native_toc and args.render):
        raise ValueError("--insert-toc-after requires --native-toc --render --trusted.")
    if args.render and not args.trusted:
        raise ValueError("Only render trusted local files with --trusted.")
    renderer=getattr(args,"renderer",None)
    uno=getattr(args,"uno_python",None)
    if renderer and not args.render:
        raise ValueError("--renderer requires --render --trusted.")
    if uno and renderer!="libreoffice":
        raise ValueError("--uno-python requires --renderer libreoffice.")
    if renderer=="libreoffice":
        from .libreoffice import render
        from functools import partial
        render_job=partial(render,python=uno)
    else:
        render_job=proof.render_word
    if args.source.suffix.lower()!=".docx":
        raise ValueError("Expected DOCX.")
    writing=any((args.fix_images,getattr(args,"fit_images",False),args.align_toc,args.native_toc,args.bind_sources,args.keep_tables))
    original,initial,digest=read_package(args.source)
    from . import quality
    previous=quality.prior(args.source,digest,getattr(args,"prior_report",None))
    if writing and blockers(original,initial):
        raise ValueError("Resolve protection, signatures and revisions before editing.")
    if args.render:
        proof._preflight(original,initial)
    with storage.fresh_dir(args.out) as folder:
        changes=[]
        doc=args.source
        if writing:
            parts,root,_=read_package(doc)
            changes=_fix(parts,root,args)
            doc=folder/"formatted.docx"
            if any(row["status"]=="已修复" for row in changes):
                write_package(doc,parts,root)
            else:
                copyfile(args.source,doc)
        elif deliver:
            doc=folder/"formatted.docx"
            copyfile(args.source,doc)
        parts,root,new_digest=read_package(doc)
        if not changes and new_digest!=digest:
            raise ValueError("Unmodified copy differs from the original.")
        _check_copy(original,parts,root,initial,False,args.insert_toc_after)
        styles=Styles(parts)
        rows,_=classify(root,styles)
        state={}
        proof_checks=[]
        positions={}
        if args.render:
            pdf=folder/"proof.pdf"
            proof_checks=render_job(doc,pdf,delivery=state)
            if args.native_toc:
                if any(r["code"] in ("WORD.reopen","WORD.fields") and r["status"]!="通过" for r in proof_checks):
                    raise ValueError("Word layout or fields unstable. No TOC cache written.")
                _,sync=toc.refreshed_labels(root,rows,state["toc_lines"],replace=True)
                if sync:
                    changes.extend(sync)
                    # Refresh only simple page labels, never import Word's rewritten package.
                    with tempfile.TemporaryDirectory(dir=folder) as temp:
                        cache=Path(temp)/"checked.docx"
                        write_package(cache,parts,root)
                        cache.replace(doc)
                        state={}
                        proof_checks=render_job(doc,Path(temp)/"proof.pdf",delivery=state)
                        (Path(temp)/"proof.pdf").replace(pdf)
                    parts,root,new_digest=read_package(doc)
                    styles=Styles(parts)
                    rows,_=classify(root,styles)
                    _check_copy(original,parts,root,initial,True,args.insert_toc_after)
                    if any(r["code"] in ("WORD.reopen","WORD.fields") and r["status"]!="通过" for r in proof_checks):
                        raise ValueError("Word layout or fields unstable after refresh.")
            refreshed,_=toc.refreshed_labels(root,rows,state["toc_lines"])
            if args.native_toc and any(r["status"]!="通过" for r in refreshed):
                raise ValueError("Refreshed TOC did not stabilize.")
            proof_checks.extend(refreshed)
            from .folio import bind
            bind(state,parts,root,rows)
            proof_digest=proof._digest(pdf)
            from . import number_labels
            number_labels.check(root,state,proof_checks)
            proof_checks.extend(proof.scan_pdf(pdf,toc_state=state,**({"expect_fonts":required_fonts} if required_fonts else {})))
            if deliver:
                from . import portability
                evidence=portability.inspect(parts,root,pdf,renderer or "word",proof_checks)
                storage.dump(folder/"compatibility.json",dict(evidence,source_sha256=new_digest,pdf_sha256=proof_digest))
            if args.keep_tables:
                wanted=set(map(int,args.keep_tables.split(",")))
                pages={r["number"]:r for r in state["tables"]}
                for i in sorted(wanted):
                    t=pages.get(i)
                    status=("未实测" if not t else "通过" if t["first"]==t["last"] else "不符合")
                    proof_checks.append(report.record("tables","TBL.kept",f"第 {i} 张表",status,t,"one page",
                                                      "检查指定短表起止页是否相同。"))
            positions={v["paragraph"]:(v["objectPage"],v["sourcePage"]) for v in state["positions"]}
            if proof._digest(pdf)!=proof_digest:
                raise ValueError("PDF changed while checking.")
            storage.dump(folder/"pagination.json",dict(source_sha256=new_digest,pdf_sha256=proof_digest,
                         renderer=renderer or "word",toc_validation=state.get("verification",[]),
                         positions=state["positions"],tables=state["tables"],toc_entries=len(state["toc_lines"] or state.get("static_lines",[])),
                         toc_origin=state.get("toc_origin","none"),
                         native_numbers=state.get("native_numbers",[])))
        checks=review(parts,root,rows)+source_checks(root,positions)
        checks.extend(quality.references(root,rows))
        checks.extend(previous)
        checks.extend(c for c in changes if c["status"]!="已修复")
        checks.extend(proof_checks)
        if not args.render:
            checks.append(report.record("visual-qa","QA.proof","校样","未实测","DOCX","Word + PDF",
                                        "结构检查不能证明分页、页码或图片显示正常。"))
        if args.require_toc and toc._field_count(root)!=1:
            checks.append(report.record("review","TOC.required","目录","不符合",toc._field_count(root),1,
                                        "本次验收要求单个 Word 原生目录。"))
        if sha(args.source.read_bytes())!=digest or sha(doc.read_bytes())!=new_digest:
            raise ValueError("Input changed during inspection.")
        meta={"任务":"finish","原稿 SHA-256":digest,"复查文件 SHA-256":new_digest}
        if args.render:
            meta["校样 SHA-256"]=proof_digest
        result=report.write(folder,meta,checks,changes)
        if deliver:
            from . import pairs
            return pairs.seal(folder,renderer or "word",result,digest)
        return result
