"""Explicit table sampling and conservative slot filling."""
import re
from collections import Counter
from .package import W, M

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


def fill(parts, root, values):
    """Literal substitutions may span adjacent runs with different formatting."""
    if not isinstance(values,dict) or not values:
        raise ValueError("请提供非空 JSON 对象，键名对应双花括号内的槽位名")
    tokens = {}
    for key,value in values.items():
        if (not re.fullmatch(r"[\w.-]{1,80}",key) or not isinstance(value,str)
                or any(c in value for c in ("\n","\r","\t","{{","}}"))):
            raise ValueError("仅支持名为字母、汉字、数字、点、下划线或连字符的单行文本槽位")
        tokens["{{"+key+"}}"] = value
    counts = Counter()
    matcher = re.compile("|".join(map(re.escape,tokens)))
    from .styles import _runs_in_fields
    fields = _runs_in_fields(root)
    for p in root.find(W+"body").iter(W+"p"):
        nodes = list(p.iter(W+"t"))
        original = "".join(n.text or "" for n in nodes)
        hits = list(matcher.finditer(original))
        if not hits:
            continue
        if (any(n.tag in INLINE_RISK or n in fields for n in p.iter())
                or any(n.tag in (W+"sdt", W+"txbxContent") for n in p.iterancestors())
                or any(t.getparent().tag!=W+"r" or t.getparent().getparent()!=p for t in nodes)):
            raise ValueError("槽位位于域、链接、控件或复杂段落内，请改用独立普通文本槽位")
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
    if tokens.keys()-counts.keys():
        raise ValueError("存在未找到的槽位，请检查键名与模板")
    return [dict(module="fill",code="fill.slots",location="正文与表格",status="已修复",
                 actual=sum(counts.values()),expected=len(tokens),detail="替换次数与槽位种类，值未写入报告")]
