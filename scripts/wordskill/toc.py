"""Conservative single-TOC support. Never regenerate a user's field result from text."""
from collections import Counter
import re
from lxml import etree as ET
from .package import W
from .roles import text
from .report import record


def _entry_text(p):
    return "".join("\t" if node.tag == W+"tab" else node.text or ""
                   for node in p.iter(W+"t", W+"tab")
                   if node.getparent().tag == W+"r").strip()


def _key(value):
    return "".join(value.split())


def _field_state(root):
    """Only a balanced begin/instruction/separate/result/end sequence is a usable complex TOC."""
    stack=[]
    count=0
    invalid=False

    def toc_field(instruction):
        return bool(re.match(r"^\s*TOC\b",instruction,re.I))

    for el in root.iter(W+"fldSimple",W+"fldChar",W+"instrText"):
        if el.tag==W+"fldSimple":
            if toc_field(el.get(W+"instr","")):
                count+=1
        elif el.tag==W+"instrText":
            if stack and not stack[-1]["result"]:
                stack[-1]["code"].append(el.text or "")
            elif toc_field(el.text or ""):
                invalid=True
        else:
            kind=el.get(W+"fldCharType")
            if kind=="begin":
                stack.append(dict(code=[],result=False))
            elif kind=="separate" and stack:
                if stack[-1]["result"] and toc_field("".join(stack[-1]["code"])):
                    invalid=True
                stack[-1]["result"]=True
            elif kind=="end" and stack:
                entry=stack.pop()
                if toc_field("".join(entry["code"])):
                    if entry["result"]:
                        count+=1
                    else:
                        invalid=True
    if any(toc_field("".join(f["code"])) for f in stack):
        invalid=True
    return count,invalid


def _field_count(root):
    count,invalid=_field_state(root)
    return 0 if invalid else count


def entry_paragraphs(root,rows):
    """Read a single TOC result, including content controls, without renumbering the body."""
    direct=[p for _,p,role,_ in rows if role=="toc" and _entry_text(p)]
    if _field_count(root)!=1:
        return direct
    stack=[]
    body=root.find(W+"body")
    found={}
    for el in body.iter(W+"fldChar", W+"instrText", W+"t"):
        if el.tag==W+"fldChar":
            kind=el.get(W+"fldCharType")
            if kind=="begin":
                stack.append(["",False,False])
            elif kind=="separate" and stack:
                stack[-1][1]=True
                stack[-1][2]=bool(re.match(r"^\s*TOC\b",stack[-1][0],re.I))
            elif kind=="end" and stack:
                stack.pop()
        elif el.tag==W+"instrText" and stack and not stack[-1][1]:
            stack[-1][0]+=el.text or ""
        elif el.tag==W+"t" and any(item[2] for item in stack):
            p=next(el.iterancestors(W+"p"),None)
            if p is None or p.getparent() is body:
                continue
            if not all(a.tag in (W+"sdt",W+"sdtContent") for a in p.iterancestors()
                       if a is not body and a is not root):
                continue
            if (el.text or "").strip():
                found[p]=None
    if found:
        if direct:
            return []  # Mixed scopes cannot be safely associated.
        return list(found)
    return direct


def _right(p, styles):
    # Direct clears mask inherited stops. Multiple distinct right stops are ambiguous.
    tabs = {}
    for pp in styles.paragraph_properties(p):
        if pp is not None:
            for stop in pp.findall(W+"tabs/"+W+"tab"):
                tabs.setdefault(stop.get(W+"pos"),stop.get(W+"val"))
    values = [int(k) for k,v in tabs.items() if k and k.isdigit() and len(k)<8 and v=="right"]
    return values[0] if len(values)==1 else None


def _simple(p):
    return (all(c.tag in (W+"pPr", W+"r") for c in p)
            and all(c.tag in (W+"rPr", W+"t", W+"tab") for r in p.findall(W+"r") for c in r)
            and p.find(W+"pPr/"+W+"sectPr") is None)


def _run(tag, **attrs):
    run = ET.Element(W+"r")
    ET.SubElement(run,W+tag,{W+k:v for k,v in attrs.items()})
    return run


def insert(root,rows,styles,after,right_cm=None):
    """Seed only an explicitly selected, empty contents section. A Word refresh is mandatory."""
    if not 1<=after<=len(rows) or rows[after-1][2]!="toc-title":
        raise ValueError("Select an inspected contents title paragraph.")
    title=rows[after-1][1]
    if _field_count(root) or any(role=="toc" for _,_,role,_ in rows):
        raise ValueError("A contents section already exists. Do not insert a second one.")
    if title.find(".//"+W+"sectPr") is not None or title.find(".//"+W+"br") is not None:
        raise ValueError("TOC title contains a break.")
    width=_width(title)
    target=round(right_cm*1440/2.54) if right_cm is not None else width
    if not width or not target or not 0<target<=width+2:
        raise ValueError("Cannot resolve TOC width.")
    heads=[(styles.level(p),text(p)) for i,p,r,_ in rows if i>after
           and styles.level(p) in (1,2,3) and text(p)]
    if not heads or not any(k==1 for k,_ in heads):
        raise ValueError("No level 1 headings to index.")
    anchor=title
    for level,label in heads:
        p=ET.Element(W+"p")
        pp=ET.SubElement(p,W+"pPr")
        tabs=ET.SubElement(pp,W+"tabs")
        ET.SubElement(tabs,W+"tab",{W+"val":"right",W+"leader":"dot",W+"pos":str(target)})
        ET.SubElement(pp,W+"ind",{W+"left":str((level-1)*420),W+"firstLine":"0"})
        run=ET.SubElement(p,W+"r")
        ET.SubElement(run,W+"t").text=label
        ET.SubElement(run,W+"tab")
        ET.SubElement(run,W+"t").text="1"
        anchor.addnext(p)
        anchor=p
    return len(heads)


def install_styles(parts,rows,styles):
    """Add missing built-in TOC styles only. Word uses these when it refreshes."""
    from copy import deepcopy
    from .package import parse,xml
    part="word/styles.xml"
    if part not in parts:
        raise ValueError("Missing styles.xml")
    sheet=parse(parts[part])
    entries=[p for _,p,role,_ in rows if role=="toc" and _entry_text(p)]
    levels=[styles.level(p) for _,p,role,_ in rows if role!="toc" and styles.level(p) in (1,2,3) and text(p)]
    defined=set()
    for style in sheet.findall(W+"style"):
        defined.add(_key(style.get(W+"styleId","")).lower())
        name=style.find(W+"name")
        if name is not None:
            defined.add(_key(name.get(W+"val","")).lower())
    created=[]
    for p,level in zip(entries,levels):
        sid="TOC"+str(level)
        if sid.lower() in defined or "目录"+str(level) in defined:
            continue
        pp=p.find(W+"pPr")
        if pp is None:
            continue
        tag=ET.SubElement(sheet,W+"style",{W+"type":"paragraph",W+"styleId":sid})
        ET.SubElement(tag,W+"name",{W+"val":"toc "+str(level)})
        base=pp.find(W+"pStyle")
        if base is not None and base.get(W+"val"):
            ET.SubElement(tag,W+"basedOn",{W+"val":base.get(W+"val")})
        props=ET.SubElement(tag,W+"pPr")
        for key in ("tabs","spacing","ind","jc"):
            item=pp.find(W+key)
            if item is not None:
                props.append(deepcopy(item))
        rp=p.find(W+"r/"+W+"rPr")
        if rp is not None:
            new=ET.SubElement(tag,W+"rPr")
            for key in ("rFonts","b","i","sz","szCs"):
                item=rp.find(W+key)
                if item is not None:
                    new.append(deepcopy(item))
        created.append(sid)
        defined.add(sid.lower())
    if created:
        parts[part]=xml(sheet)
    return created


def _wrap(entries):
    first,last = entries[0],entries[-1]
    offset = int(first.find(W+"pPr") is not None)
    instr = _run("instrText")
    instr[0].set("{http://www.w3.org/XML/1998/namespace}space","preserve")
    instr[0].text = ' TOC \\o "1-3" \\h \\z \\u '
    first.insert(offset,_run("fldChar",fldCharType="begin"))
    first.insert(offset+1,instr)
    first.insert(offset+2,_run("fldChar",fldCharType="separate"))
    last.append(_run("fldChar",fldCharType="end"))


def _width(p):
    for node in (p,*p.itersiblings()):
        sec = node if node.tag==W+"sectPr" else node.find(W+"pPr/"+W+"sectPr")
        if sec is None:
            continue
        try:
            size = sec.find(W+"pgSz")
            mar = sec.find(W+"pgMar")
            cols = sec.find(W+"cols")
            if cols is not None and (cols.get(W+"num","1")!="1" or len(cols)>1):
                return None
            return int(size.get(W+"w"))-sum(int(mar.get(W+k,"0" if k=="gutter" else None))
                                            for k in ("left","right","gutter"))
        except (AttributeError,ValueError,TypeError):
            return None


def analyze(root, rows, styles, *, align=False, native=False, right_cm=None):
    entries = entry_paragraphs(root,rows)
    fields = _field_count(root)
    titles = [p for _,p,role,_ in rows if role=="toc-title"]
    checks,changes = [],[]
    def add(code,status,actual,expected,detail):
        row=record("review","TOC."+code,"目录",status,actual,expected,detail)
        (changes if status=="已修复" else checks).append(row)
    if _field_state(root)[1]:
        add("structure","不符合",0,1,"目录域起止或分隔标记不完整，请先修复域结构。")
        if native or align:
            raise ValueError("目录域结构不完整 / Incomplete TOC field.")
        return checks,changes
    if not entries and not fields and not titles:
        if native or align:
            raise ValueError("未识别目录。请先标明目录标题和条目 / No TOC detected.")
        return checks,changes
    if not entries:
        add("entries","未实测",0,">0","未读取到目录条目，请检查嵌套控件或空目录并在 Word 中更新。")
        if native or align:
            raise ValueError("未识别可编辑的目录条目 / No supported TOC entries.")
    if fields != 1:
        add("native","待复核",fields,1,"目录不是单个自动域，请核对静态页码和更新能力。")
    else:
        add("native","通过",1,1,"已识别目录域，需核对刷新后的内容。")
    if not entries:
        return checks,changes
    if entries[0].getparent() is not root.find(W+"body"):
        add("entries","通过",len(entries),">0","已读取内容控件中的目录条目，正文段号保持不变。")
        if align or right_cm is not None:
            raise ValueError("Do not rewrite tab stops inside content controls.")
    parsed=[_entry_text(p).rpartition("\t") for p in entries]
    stops=[_right(p,styles) for p in entries]
    hist=Counter(stops)
    actual={str(k):n for k,n in hist.items()}
    target=round(right_cm*1440/2.54) if right_cm is not None else max((v for v in stops if v),default=None)
    width=_width(entries[0])
    if None in hist or not target or target<=0 or (width and target>width+2):
        add("alignment","待复核",actual,"twips","制表位缺失、超出版心或存在多种右制表位，请对照模板。")
    elif len(hist)>1 or stops[0]!=target:
        add("alignment","不符合",actual,target,"目录页码右制表位不统一。仅标题左缩进应随层级变化。")
    else:
        add("alignment","通过",actual,target,"目录右端一致，仍需核对实际校样。")
    if any(not sep or not title.strip() or not re.fullmatch(r"\d+|[ivxlcdm]+",label,re.I)
           for title,sep,label in parsed):
        add("labels","待复核",len(entries),"title + Tab + page","部分目录行没有独立的制表符与页码。")
    if not (native or align):
        return checks,changes
    if (len(titles)>1 or fields>1 or any(a.getnext() is not b for a,b in zip(entries,entries[1:]))
            or any(styles.incomplete(p) for p in entries)
            or any(c["code"]=="TOC.labels" for c in checks)):
        raise ValueError("目录范围或内容不明确 / Ambiguous TOC. Inspect manually.")
    if align:
        if (not width or not target or not 0<target<=width+2 or None in hist
                or any(_width(p)!=width for p in (entries[0],entries[-1]))):
            raise ValueError("目录页宽或制表位不明确 / Unresolved TOC geometry.")
        for p,old in zip(entries,stops):
            if old==target:
                continue
            right=[t for t in p.findall(W+"pPr/"+W+"tabs/"+W+"tab") if t.get(W+"val")=="right"]
            if len(right)!=1 or any(t.get(W+"val")=="clear" for t in right[0].getparent()):
                raise ValueError("不改写继承或清除型制表位 / Complex tab stops.")
            right[0].set(W+"pos",str(target))
            if _right(p,styles)!=target:
                raise ValueError("存在继承制表位冲突 / Inherited stop conflict.")
            add("alignment","已修复",old,target,"仅调整目录页码的右制表位。")
    if native and not fields:
        headings=[text(p) for _,p,role,_ in rows if role!="toc" and styles.level(p) in (1,2,3) and text(p)]
        if (not all(_simple(p) for p in entries)
                or any(p.find(".//"+W+"br") is not None for p in entries)
                or [_key(t) for t,_,_ in parsed]!=list(map(_key,headings))):
            raise ValueError("仅转换与一级至三级标题逐条一致的简单静态目录 / Heading mismatch or complex TOC.")
        if len(set(_right(p,styles) for p in entries))!=1 or None in stops:
            raise ValueError("请先统一目录右制表位 / Align TOC first.")
        _wrap(entries)
        add("native","已修复",0,1,"保留目录显示文字，加入可更新的 Word 目录域。")
    return checks,changes


def refreshed_labels(root, rows, labels, *, replace=False):
    """Check Word's refreshed TOC against the original cached title sequence before any write."""
    ps=entry_paragraphs(root,rows)
    if not ps and not labels:
        return [],[]
    old=[_entry_text(p).rpartition("\t") for p in ps]
    new=[line.strip().rpartition("\t") for line in labels]
    same=(_field_count(root)==1 and len(old)==len(new) and bool(new)
          and all(sep and newsep and _key(t)==_key(u) and re.fullmatch(r"\d{1,6}|[ivxlcdm]{1,12}",n,re.I)
                  for (t,sep,_),(u,newsep,n) in zip(old,new)))
    if not same:
        if replace:
            raise ValueError("刷新后条目不匹配，已停止 / Refreshed TOC titles differ.")
        return [record("review","TOC.refresh","目录","未实测",len(new),len(old),
                       "无法逐项核对刷新后的目录标题和页码。")],[]
    differences=[(p,a[2],b[2]) for p,a,b in zip(ps,old,new) if a[2]!=b[2]]
    if differences and replace:
        for p,a,b in differences:
            ts=[t for t in p.iter(W+"t") if t.text and t.text.strip()]
            if (not ts or ts[-1].text!=a or not re.fullmatch(r"\d{1,6}",a) or not b.isdecimal()
                    or any(True for _ in p.iter(W+"fldSimple"))
                    or any(s.find(W+"sdtPr/"+W+"lock") is not None for s in p.iterancestors(W+"sdt"))
                    or any(c.get(W+"fldLock","0") not in ("0","false","off") for c in root.iter(W+"fldChar"))):
                raise ValueError("复杂或锁定的页码保留原状 / Complex or locked TOC cache.")
            ts[-1].text=b
        return [],[record("review","TOC.cache","目录","已修复",len(differences),0,"已同步排版引擎刷新后的页码。")]
    return [record("review","TOC.refresh","目录","不符合" if differences else "通过",
                   {"entries":len(new),"stale":len(differences)},0,"逐项比较目录缓存与排版引擎刷新后的标题和页码。")],[]
