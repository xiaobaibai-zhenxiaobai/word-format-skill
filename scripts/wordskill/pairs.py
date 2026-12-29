"""Bind an editable copy and its PDF proof. Integrity checks, not signatures."""
from pathlib import Path
import platform

from . import __version__, proof, report, report_en, storage

SCHEMA = "word-format-delivery/1"
FILES = ("formatted.docx","proof.pdf","pagination.json","compatibility.json",
         "report.json","report.en.json","report.html","report.en.html","summary.json","delivery.txt")
RENDERERS = {"word":"Windows","libreoffice":"Linux"}


def _hashes(folder):
    result = {}
    if any(item.name not in FILES and item.suffix.casefold() in
           {".docx",".doc",".docm",".dotx",".dotm",".dot",".pdf"} for item in folder.iterdir()):
        raise ValueError("目录中还有其他 Word 或 PDF 文件，请关闭编辑器并隔离旧稿 / Additional Word or PDF file")
    for name in FILES:
        f = folder/name
        if f.is_symlink() or not f.is_file() or not f.stat().st_size:
            raise ValueError("缺少交付文件 / Missing regular delivery file: "+name)
        result[name] = proof._digest(f)
    return result


def _state(verdict):
    return "checked_in_scope" if verdict=="范围内通过" else "draft_review_required"


def seal(folder,renderer,result,source_digest):
    state = _state(result["verdict"])
    note = (f'{result["verdict"]} / {report_en.VERDICT[result["verdict"]]}\n'
            f'{renderer} · {state}\n\n'
            'formatted.docx 用于编辑。proof.pdf 用于固定版面阅读和打印。\n'
            '先查看 report.html 并逐页复核。待复核、未通过或证据不足的文件仅供审阅。\n'
            '在手机上优先查看 PDF。查看可编辑稿时选择打印布局并关闭重排。未在手机或 WPS 实机验证。\n'
            '修改 DOCX 后重新生成校样。不要将本地报告或原稿上传到公开渠道。\n\n'
            'Use formatted.docx for editing and proof.pdf for fixed-layout viewing or printing.\n'
            'Read report.en.html and inspect the pages. Unresolved findings mean this is a draft.\n'
            'Prefer PDF on mobile. For DOCX use print layout with reflow off. Phones and WPS were not tested.\n'
            'Regenerate the proof after edits. Keep reports and manuscripts private.\n')
    if state=="draft_review_required":
        note="仅供复核，勿当作终稿交付 / DRAFT — review before distribution\n"+note
    (folder/"delivery.txt").write_text(note,encoding="utf-8",newline="\n")
    manifest = dict(schema=SCHEMA,version=__version__,renderer=renderer,platform=platform.system(),
                    source_sha256=source_digest,files=_hashes(folder),status=state,
                    verdict=result["verdict"],mobile="not_tested",cross_platform="not_tested")
    storage.dump(folder/"delivery.json",manifest)
    verify(folder)
    return dict(result,delivery=state,files=["formatted.docx","proof.pdf"],manifest="delivery.json")


def _read(folder):
    folder = Path(folder)
    if not folder.is_dir() or (folder/"delivery.json").is_symlink():
        raise ValueError("请指定完整交付目录 / Expected delivery directory")
    m = storage.load_json(folder/"delivery.json")
    if not isinstance(m,dict) or m.get("schema")!=SCHEMA or m.get("renderer") not in RENDERERS:
        raise ValueError("不支持的交付清单 / Unsupported manifest")
    hashes = _hashes(folder)
    if hashes!=m.get("files"):
        raise ValueError("交付文件摘要不符 / Delivery file has changed")
    page,env,raw,en,summary = (storage.load_json(folder/name) for name in
            ("pagination.json","compatibility.json","report.json","report.en.json","summary.json"))
    if any(not isinstance(v,dict) for v in (page,env,raw,en,summary)):
        raise ValueError("交付证据结构错误 / Invalid evidence")
    doc,pdf = hashes["formatted.docx"],hashes["proof.pdf"]
    backend = m["renderer"]
    verdict = report.status_of(raw["checks"])
    meta = raw["meta"]
    required = {"PORT.embedded","PORT.families","WORD.reopen" if backend=="word" else "LO.layout"}
    if not (m["platform"]==RENDERERS[backend] and m["version"]==raw["version"]==en["version"]==summary["version"]
            and type(env["pdf"]["pages"]) is int and 1<=env["pdf"]["pages"]<=2000
            and env["mobile"]==env["second_engine"]=="not_tested"
            and page["renderer"]==env["renderer"]==backend
            and meta["任务"]=="finish" and meta["原稿 SHA-256"]==m["source_sha256"]
            and doc==meta["复查文件 SHA-256"]==page["source_sha256"]==env["source_sha256"]
            and pdf==meta["校样 SHA-256"]==page["pdf_sha256"]==env["pdf_sha256"]
            and verdict==raw["verdict"]==m["verdict"]==summary["zh"]["verdict"]
            and raw["summary"]==summary["zh"]["summary"] and en["summary"]==summary["en"]["summary"]
            and en["verdict"]==report_en.VERDICT[verdict]==summary["en"]["verdict"]
            and required<={c["code"] for c in raw["checks"]}
            and m["status"]==_state(verdict) and m["mobile"]==m["cross_platform"]=="not_tested"):
        raise ValueError("交付证据未对应同一副本 / Delivery records do not match the checked pair")
    return m,page,env


def _alerts(folder,digest):
    """Rerun the local reference check even on a pair from a previous release."""
    from .package import read_package
    from .roles import classify
    from .styles import Styles
    from .quality import references
    parts,root,found=read_package(Path(folder)/"formatted.docx")
    if found!=digest:
        raise ValueError("DOCX changed during reference check.")
    return sorted({item["code"] for item in references(root,classify(root,Styles(parts))[0])})


def verify(folder):
    m,_,env = _read(folder)
    alerts=_alerts(folder,m["files"]["formatted.docx"])
    verdict=m["verdict"]
    if alerts and verdict in ("范围内通过","证据不足"):
        verdict="需复核"
    return dict(verdict=verdict,delivery=_state(verdict),integrity="verified",
                recorded_verdict=m["verdict"],reference_alerts=alerts,rendered_again=False,
                renderer=m["renderer"],pages=env["pdf"]["pages"])


def _series(page):
    return dict(toc=[{k:e.get(k) for k in ("index","toc_page","physical_page","label","number","status")}
                     for e in page["toc_validation"]],
                native_numbers=page.get("native_numbers",[]),
                tables=[{k:e.get(k) for k in ("number","first","last","repeatHeader")} for e in page["tables"]],
                sources=[{k:e.get(k) for k in ("paragraph","objectPage","sourcePage")} for e in page["positions"]])


def _labels(word,writer):
    """Keep the printed folio separate from both physical page positions."""
    changes,unknown=[],[]
    count=max(len(word),len(writer))
    for i in range(count):
        if i>=min(len(word),len(writer)):
            unknown.append(i+1)
            continue
        a,b=word[i],writer[i]
        if any(row.get("index")!=i+1 or row.get("status")!="verified"
               or not str(row.get("label") or "").strip() for row in (a,b)):
            unknown.append(i+1)
        elif a["label"]!=b["label"]:
            changes.append(dict(index=i+1,word=a["label"],libreoffice=b["label"]))
    return dict(compared=count-len(unknown),changed=changes,unverified=unknown)


def compare(args):
    left,a,x = _read(args.source)
    right,b,y = _read(args.other)
    doc = left["files"]["formatted.docx"]
    if doc!=right["files"]["formatted.docx"]:
        raise ValueError("两份 DOCX 不同，请用同一最终副本分别出校样 / Expected byte-identical checked DOCX files")
    if left["renderer"]==right["renderer"]:
        raise ValueError("请使用不同的排版引擎 / Expected Word and LibreOffice")
    checks = proof.compare_pdf(args.source/"proof.pdf",args.other/"proof.pdf")
    def finding(code,status,have,goal,detail):
        checks.append(report.record("compatibility","PAIR."+code,"DOCX / PDF",status,have,goal,detail))
    states = {m["renderer"]:m["status"] for m in (left,right)}
    finding("inputs","通过" if set(states.values())=={"checked_in_scope"} else "待复核",states,
            "checked_in_scope","任一环境的校样有待处理项目时，先复核原报告。")
    alerts=_alerts(args.source,doc)
    comparison = dict(reference_alerts=alerts)
    if alerts:
        finding("references","待复核",alerts,"matching REF targets",
                "同稿仍有未绑定的引用或疑似正文误编号。请回到原稿确认。")
    first,second = _series(a),_series(b)
    for key in first:
        p,q = first[key],second[key]
        diffs = [i+1 for i in range(max(len(p),len(q))) if i>=min(len(p),len(q)) or p[i]!=q[i]]
        fields=sorted({k for row in (*p,*q) for k in row})
        by_field={k:[i for i in diffs if i>min(len(p),len(q)) or p[i-1].get(k)!=q[i-1].get(k)]
                  for k in fields}
        comparison[key] = dict(counts=[len(p),len(q)],different=diffs,different_by_field=by_field)
        if p or q:
            incomplete=(key in ("native_numbers","toc") and any(r.get("status")!="verified" for r in (*p,*q)))
            if key=="toc":
                incomplete=incomplete or bool(_labels(p,q)["unverified"])
            elif key=="native_numbers":
                incomplete=incomplete or bool(alerts)
            finding(key,"待复核" if diffs or incomplete else "通过",
                    dict(counts=comparison[key]["counts"],different=len(diffs),
                         by_field={k:len(v) for k,v in by_field.items() if v}),
                    "same",
                    "对照题注与公式的编号书签、章号和正文引用，分别查看两端核验状态。"
                    if key=="native_numbers" else "按记录顺序核对目录页码、表格起止页或图表来源所在页。")
            if key=="toc":
                labels=_labels(p,q) if left["renderer"]=="word" else _labels(q,p)
                comparison["toc_labels"]=labels
                issue=labels["changed"] or labels["unverified"]
                finding("toc_labels","待复核" if issue else "通过",
                        dict(compared=labels["compared"],changed=len(labels["changed"]),
                             unverified=len(labels["unverified"]),examples=labels["changed"][:5]),
                        "matching verified target labels",
                        "单独核对正文印刷页码。物理位置变化可能不影响页码。完整差异和未核验序号见 comparison.json。")
    fonts = [sorted(set(v["pdf"]["embedded"]+v["pdf"]["unembedded"])) for v in (x,y)]
    from .portability import family
    font_review={}
    for v,names in zip((x,y),fonts):
        font_review[v["renderer"]]=dict(families=sorted({family(s) for s in names}),
            absent=v["absent_families"],unembedded=v["pdf"]["unembedded"],
            unresolved=v["docx"]["unresolved"],unknown_pages=v["pdf"]["unknown_pages"])
    comparison["font_review"]=font_review
    risk=fonts[0]!=fonts[1] or any(not r["families"] or r["absent"] or r["unembedded"]
                                  or r["unknown_pages"] or r["unresolved"] for r in font_review.values())
    finding("fonts","待复核" if risk else "通过",font_review,"same confirmed fonts",
            "逐端检查缺失、未嵌入和未解析字体。字体名相同也需留意替换和局部字形。")
    comparison["layout_review_pages"]=[c["page"] for c in checks
        if c["code"]=="COMP.page" and c["status"]!="通过"]
    counts = [x["pdf"]["pages"],y["pdf"]["pages"]]
    finding("pages","通过" if counts[0]==counts[1] else "不符合",counts,"same",
            "分页差异会影响页码和目录，请以交付环境为准。")
    if (left!=_read(args.source)[0] or right!=_read(args.other)[0]):
        raise ValueError("比较期间交付文件已变化 / Delivery changed during comparison")
    with storage.fresh_dir(args.out) as folder:
        storage.dump(folder/"comparison.json",dict(docx_sha256=doc,engines=[m["renderer"] for m in (left,right)],
                     pdf_sha256=[m["files"]["proof.pdf"] for m in (left,right)],pages=counts,
                     states=states,mobile="not_tested",fonts=fonts,**comparison))
        return report.write(folder,{"任务":"compat","复查文件 SHA-256":doc,
                                   "校样 SHA-256":left["files"]["proof.pdf"],
                                   "第二份校样 SHA-256":right["files"]["proof.pdf"]},checks)
