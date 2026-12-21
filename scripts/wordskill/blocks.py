"""Explicit table sampling and conservative slot filling."""
import re
from collections import Counter
from .package import W, M, R, parse, xml, signature

INLINE_RISK = {W+k for k in ("sdt","fldSimple","fldChar","instrText","drawing","pict","object","altChunk","txbxContent","hyperlink","bookmarkStart","bookmarkEnd","footnoteReference","endnoteReference","commentRangeStart","sym","tab","br","cr")} | {M+"oMath"}


def cell_rows(root, styles, spec):
    """Table coordinates refer to XML rows and physical cells, including gridSpan."""
    if not spec:
        return []
    result = []
    tables = root.find(W+"body").findall(W+"tbl")
    seen = set()
    for entry in spec.split(","):
        if not re.fullmatch(r"[1-9]\d*:\d+",entry):
            raise ValueError("--cells 应形如 1:1,2:2，表号从 1 起，冒号后为表头行数")
        index, headers = map(int,entry.split(":"))
        if index in seen or not 1 <= index <= len(tables):
            raise ValueError("表号重复或越界")
        seen.add(index)
        table = tables[index-1]
        trs = table.findall(W+"tr")
        if headers>len(trs) or table.find(".//"+W+"tbl") is not None:
            raise ValueError("表头行数越界或含嵌套表，不能批量套用单元格格式")
        for row,tr in enumerate(trs,1):
            for column,tc in enumerate(tr.findall(W+"tc"),1):
                for n,p in enumerate(tc.findall(W+"p"),1):
                    if not any((t.text or "").strip() for t in p.iter(W+"t")):
                        continue
                    role = "custom-t"+str(index)+("-head" if row<=headers else "-body")
                    result.append((f"表{index}行{row}格{column}段{n}",p,role,styles.name(p)))
    return result


def stories(parts,root,include=("header","footer")):
    """Unique, locally referenced, conventional Word story parts. Never follow external targets."""
    if not include:
        return
    refs={}
    for section in root.iter(W+"sectPr"):
        if section.getparent().tag not in (W+"body",W+"pPr"):
            continue
        if not any(a.tag==W+"body" for a in section.iterancestors()):
            continue
        for node in section:
            for kind in include:
                if node.tag==W+kind+"Reference":
                    rid=node.get(R+"id")
                    if not rid or rid in refs and refs[rid]!=kind:
                        raise ValueError("页眉页脚关系无效")
                    refs[rid]=kind
    if not refs:
        return
    rels=parse(parts["word/_rels/document.xml.rels"])
    seen=set()
    for rid,kind in refs.items():
        rel=[r for r in rels if r.get("Id")==rid]
        if (len(rel)!=1 or rel[0].get("TargetMode","Internal")!="Internal"
                or rel[0].get("Type")!=R[1:-1]+"/"+kind):
            raise ValueError("页眉页脚关系缺失、重复或非内部关系")
        target=rel[0].get("Target","")
        if not re.fullmatch(r"(?:/word/)?"+kind+r"[0-9]*\.xml",target):
            raise ValueError("不支持非常规页眉页脚路径")
        name="word/"+target.split("/")[-1]
        if name in seen:
            continue
        seen.add(name)
        story=parse(parts[name])
        if story.tag!=W+("hdr" if kind=="header" else "ftr"):
            raise ValueError("页眉页脚类型不匹配")
        yield name,story


def story_index(parts,root,preview):
    result=[]
    try:
        for name,story in stories(parts,root):
            text=" ".join("".join(t.text or "" for t in p.iter(W+"t"))
                          for p in story.iter(W+"p"))
            item=dict(part=name,slots=len(re.findall(r"{{[\w.-]{1,80}}}",text)))
            if preview:
                item["preview"]=text[:64]
            result.append(item)
    except (KeyError,ValueError,SyntaxError):
        result.append(dict(review="Unsupported or missing header/footer relationship"))
    return result


def fill(parts,root,values,scope="body",literal=False,expected=None):
    """Process each shared part once, validating all matches before packaging."""
    scopes=scope.split(",")
    if len(set(scopes))!=len(scopes) or set(scopes)-{"body","header","footer"}:
        raise ValueError("--parts 仅支持 body,header,footer")
    if literal and ("body" in scopes or type(expected)!=int or expected<1
                    or not isinstance(values,dict) or len(values)!=1):
        raise ValueError("原文纠错仅限页眉页脚，需一对原文和新值及正数 --expected-count")
    if not literal and expected is not None:
        raise ValueError("--expected-count 仅用于 --literal")
    if not isinstance(values,dict) or not values:
        raise ValueError("请提供非空 JSON 对象，键名对应双花括号内的槽位名")
    tokens={}
    for key,value in values.items():
        if (not isinstance(key,str) or not isinstance(value,str)
                or any(c in value for c in ("\n","\r","\t","{{","}}"))):
            raise ValueError("仅支持单行文本槽位")
        if literal:
            if (not key.strip() or not value.strip() or key==value or len(key)>256
                    or any(c in key for c in "\n\t\r{}") or key in value):
                raise ValueError("请使用非空且可区分的单行原文和替换值")
            tokens[key]=value
        else:
            if not re.fullmatch(r"[\w.-]{1,80}",key):
                raise ValueError("无效的单行文本槽位名")
            tokens["{{"+key+"}}"]=value
    matcher=re.compile("|".join(map(re.escape,tokens)))
    counts=Counter()
    if "body" in scopes:
        _replace(root,root.find(W+"body"),tokens,matcher,counts,literal)
    staged={}
    for name,story in stories(parts,root,set(scopes)-{"body"}):
        previous=sum(counts.values())
        before=signature(story)
        _replace(story,story,tokens,matcher,counts,literal)
        if sum(counts.values())!=previous:
            if signature(story)!=before:
                raise ValueError("页眉页脚受保护结构变化")
            staged[name]=xml(story)
    if tokens.keys()-counts.keys():
        raise ValueError("存在未找到的槽位或原文，请检查 --parts、键名与模板")
    if literal and sum(counts.values())!=expected:
        raise ValueError("页眉页脚命中数与 --expected-count 不一致，已停止")
    parts.update(staged)
    return [dict(module="fill",code="fill.literal" if literal else "fill.slots",
                 location="正文与表格" if scope=="body" else scope,status="已修复",
                 actual=sum(counts.values()),expected=expected if literal else len(tokens),
                 detail="替换次数与槽位种类，值未写入报告" if not literal else "按指定次数替换，值未写入报告",
                 changed_parts=sorted(staged))]


def _replace(root,container,tokens,matcher,counts,literal):
    from .styles import _runs_in_fields
    fields = _runs_in_fields(root)
    for p in container.iter(W+"p"):
        nodes = list(p.iter(W+"t"))
        original = "".join(n.text or "" for n in nodes)
        hits = list(matcher.finditer(original))
        if not hits:
            continue
        if (any(n.tag in INLINE_RISK or n in fields for n in p.iter())
                or any(n.tag in (W+"sdt", W+"txbxContent") for n in p.iterancestors())
                or any(t.getparent().tag!=W+"r" or t.getparent().getparent()!=p for t in nodes)):
            raise ValueError("槽位位于域、链接、控件或复杂段落内，请改用独立普通文本槽位")
        if literal and ("{{" in original or "}}" in original):
            raise ValueError("纠错段落含未填槽位，请先填写")
        positions = []
        offset = 0
        for n in nodes:
            positions.append((offset,offset+len(n.text or ""),n))
            offset = positions[-1][1]
        for hit in reversed(hits):
            counts[hit[0]] += 1
            for start,end,n in positions:
                if end<=hit.start() or start>=hit.end() or start==end:
                    continue
                a = max(0,hit.start()-start)
                b = hit.end()-start
                value = tokens[hit[0]] if start<=hit.start() else ""
                n.text = ((n.text or "")[:a]+value+(n.text or "")[b:]) or None
                n.set("{http://www.w3.org/XML/1998/namespace}space","preserve")
        if matcher.sub(lambda m:tokens[m[0]],original)!="".join(n.text or "" for n in nodes):
            raise ValueError("槽位替换复核失败")
