"""Bounded XML rules. Missing data is never an instruction to remove formatting."""
import re
from lxml import etree as ET
from .package import W, M

PARAGRAPH = {"paragraph_shading":"shd", "paragraph_borders":"pBdr", "tab_stops":"tabs"}
CELL = {"cell_shading":"shd", "cell_borders":"tcBorders", "cell_vertical_align":"vAlign"}
CJK = {"auto_space_de":"autoSpaceDE", "auto_space_dn":"autoSpaceDN", "snap_to_grid":"snapToGrid",
       "kinsoku":"kinsoku", "overflow_punct":"overflowPunct", "top_line_punct":"topLinePunct",
       "word_wrap":"wordWrap", "adjust_right_ind":"adjustRightInd"}
TAGS = PARAGRAPH | CELL | CJK
EDGES = {"pBdr":"top left bottom right between bar", "tcBorders":"top left bottom right insideH insideV"}
LINES = set("single thick double dotted dashed dotDash dotDotDash triple wave doubleWave".split())
ALIGNS = {"left", "right", "center", "decimal", "bar"}
LEADERS = {"none", "dot", "hyphen", "underscore", "heavy", "middleDot"}
TC_ORDER = ("cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection "
            "tcFitText vAlign hideMark headers cellIns cellDel cellMerge tcPrChange")
ORDER = {tag: {W+k:i for i,k in enumerate(keys.split())}
         for tag,keys in dict(EDGES, tcPr=TC_ORDER, tcMar="top left bottom right",
                              tblCellMar="top left bottom right").items()}


def _number(v, scale, low, high):
    return type(v) in (int, float) and low <= v <= high and int(v*scale) == v*scale


def _rgb(v):
    return isinstance(v, str) and bool(re.fullmatch("[A-Fa-f0-9]{6}", v))


def valid(key, v):
    if key in CJK:
        return type(v) is bool
    if key.endswith("_shading"):
        return _rgb(v)
    if key == "cell_vertical_align":
        return v in ("top", "center", "bottom")
    if key == "tab_stops":
        return (isinstance(v, list) and 1 <= len(v) <= 64
                and all(isinstance(t, dict) and set(t)=={"position_pt","align","leader"}
                        and _number(t["position_pt"], 20, 0, 1584)
                        and isinstance(t["align"], str) and t["align"] in ALIGNS
                        and isinstance(t["leader"], str) and t["leader"] in LEADERS for t in v)
                and all(a["position_pt"] < b["position_pt"] for a,b in zip(v,v[1:])))
    if key.endswith("_borders"):
        return (isinstance(v, dict) and bool(v) and set(v) <= set(EDGES[TAGS[key]].split())
                and all(isinstance(b,dict) and set(b)=={"style","width_pt","color","space_pt"}
                        and isinstance(b["style"], str) and b["style"] in LINES
                        and _number(b["width_pt"], 8, .25, 12)
                        and _number(b["space_pt"], 1, 0, 31)
                        and (b["color"]=="auto" or _rgb(b["color"])) for b in v.values()))
    return False


def flag(n):
    return {"true":True,"on":True,"1":True,"false":False,"off":False,"0":False}.get(n.get(W+"val","1"))


def _plain(element, attrs):
    if len(element) or set(element.attrib) - {W+k for k in attrs.split()}:
        raise ValueError("Unsupported markup")


def _read(key, node):
    if key in CJK or key=="cell_vertical_align":
        _plain(node, "val")
        return flag(node) if key in CJK else node.get(W+"val")
    if key.endswith("_shading"):
        _plain(node, "val color fill")
        if node.get(W+"val") not in (None, "clear") or node.get(W+"color", "auto")!="auto":
            return None
        return node.get(W+"fill","").upper()
    if node.attrib:
        return None
    if key=="tab_stops":
        stops = []
        for child in node:
            _plain(child, "pos val leader")
            if child.tag != W+"tab":
                return None
            stops.append(dict(position_pt=int(child.get(W+"pos"))/20, align=child.get(W+"val"),
                              leader=child.get(W+"leader","none")))
        return stops
    result = {}
    for e in node:
        _plain(e, "val color sz space")
        if e.tag not in ORDER[TAGS[key]] or e.tag[len(W):] in result:
            return None
        color = e.get(W+"color", "auto")
        result[e.tag[len(W):]] = dict(style=e.get(W+"val"), width_pt=int(e.get(W+"sz"))/8,
                                       color="auto" if color=="auto" else color.upper(),
                                       space_pt=int(e.get(W+"space","0")))
    return result


def _unsafe_cell(tc):
    return any(tc.find(f"{W}tcPr/{W}{kind}") is not None for kind in ("gridSpan","vMerge","hMerge")) or any(
        e.tag in (W+"sdt", W+"tbl", W+"altChunk", W+"txbxContent", W+"customXml") for e in tc.iter())


def observe(styles, p, keys=None):
    """First defined scalar wins. Never guess a merged list of tabs or borders."""
    result, limited, origins = {}, set(), {}
    properties = [*styles.paragraph_properties(p), styles.default_pp]
    tc = p.getparent()
    in_cell = tc is not None and tc.tag==W+"tc"
    for key in TAGS if keys is None else keys:
        if key in CELL and not in_cell:
            continue
        sources = [tc.find(W+"tcPr")] if key in CELL else properties
        nodes = [(i,e) for i,pr in enumerate(sources) if pr is not None for e in pr.findall(W+TAGS[key])]
        if not nodes:
            continue
        i, node = nodes[0]
        if (styles.incomplete(p) or (key in CELL and _unsafe_cell(tc)) or
                (len(nodes)>1 and (key=="tab_stops" or key.endswith("_borders") or nodes[1][0]==i))):
            limited.add(key)
            continue
        try:
            value = _read(key,node)
            if not valid(key,value):
                limited.add(key)
                continue
        except (TypeError, ValueError, OverflowError):
            limited.add(key)
            continue
        result[key] = value
        origins[key] = "direct" if i==0 else "docDefaults" if i==len(properties)-1 else "paragraph style"
    return result, limited, origins


def _ensure(parent, tag):
    current = parent.find(W+tag)
    if current is not None:
        return current
    child = ET.Element(W+tag)
    order = ORDER.get(parent.tag[len(W):])
    i = 0 if order is None else next((i for i,c in enumerate(parent)
        if order.get(c.tag, len(order)) > order[child.tag]), len(parent))
    parent.insert(i,child)
    return child


def _write(p, key, value):
    from .stylevalues import _ensure as ensure_para
    if key in CELL:
        node = _ensure(_ensure(p.getparent(), "tcPr"), TAGS[key])
    else:
        node = ensure_para(ensure_para(p,"pPr"), TAGS[key])
    if key.endswith("_shading"):
        node.set(W+"val","clear")
        node.set(W+"fill",value)
    elif key=="cell_vertical_align":
        node.set(W+"val",value)
    elif key=="tab_stops":
        # No text tabs are touched. Extra target positions have already vetoed this write.
        for child in list(node):
            node.remove(child)
        for t in value:
            ET.SubElement(node,W+"tab",{W+"pos":str(round(t["position_pt"]*20)),
                          W+"val":t["align"], W+"leader":t["leader"]})
    else:
        for name, b in value.items():
            edge = _ensure(node,name)
            edge.attrib.update({W+"val":b["style"], W+"color":b["color"],
                                W+"sz":str(round(b["width_pt"]*8)), W+"space":str(int(b["space_pt"]))})


def _protected(p, key, have, goal, origin):
    if key in CELL:
        return p.getparent().tag!=W+"tc" or _unsafe_cell(p.getparent())
    if key=="tab_stops":
        if any(n.tag in (M+"oMath",M+"oMathPara",W+"fldSimple",W+"fldChar",W+"instrText")
               for n in p.iter()):
            return True
        if have and {t["position_pt"] for t in have}-{t["position_pt"] for t in goal}:
            return True
    return origin not in (None, "direct") and (key=="tab_stops" or key.endswith("_borders"))


def check(styles, p, rule, apply):
    if not rule:
        return []
    observed, limited, origins = observe(styles, p, rule)
    rows = []
    for key, goal in rule.items():
        have = observed.get(key)
        if key.endswith("_shading"):
            goal = goal.upper()
        if key.endswith("_borders"):
            goal = {k:dict(v, color=v["color"] if v["color"]=="auto" else v["color"].upper())
                    for k,v in goal.items()}
            if have:
                have = {k:have[k] for k in goal if k in have}
        detail = ""
        if key in limited or (key in CELL and _protected(p,key,have,goal,None)):
            status,detail = "待复核","复杂属性或受保护单元格，保留原样"
        elif have==goal:
            status = "通过"
        elif key in CJK:
            status,detail = ("未实测" if have is None else "不符合"),"中文排版只读检查，缺省值不作推断"
        elif _protected(p,key,have,goal,origins.get(key)):
            status = "待复核"
            if key=="tab_stops" and have and ({t["position_pt"] for t in have}
                                               - {t["position_pt"] for t in goal}):
                detail = "稿件有模板之外的制表位，保留全部位置，请核对后手动调整"
            else:
                detail = "保留继承边框、额外制表位或域与公式布局"
        elif apply:
            _write(p,key,goal)
            updated = observe(styles,p,[key])[0].get(key)
            if key.endswith("_borders") and updated:
                updated = {k:updated.get(k) for k in goal}
            if updated!=goal:
                raise ValueError("写入后属性未能回读 "+key)
            status,detail = "已修复","写入后复查一致"
        else:
            status,detail = "不符合","与规则不符"
        rows.append(dict(code="style."+key,status=status,actual=have,expected=goal,detail=detail))
    return rows
