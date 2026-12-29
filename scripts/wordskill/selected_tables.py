"""Direct per-edge settings for regular tables and their physical cells."""
from . import attributes
from .package import W
from .native import tables
from .styles import _at

SIDES = ("top", "left", "bottom", "right")
FLAGS = {"header_rows":"tblHeader", "allow_break_across_pages":"cantSplit"}
TABLE = {f"table_padding_{s}_pt":s for s in SIDES}
CELL = {f"cell_padding_{s}_pt":s for s in SIDES}
KEYS = TABLE.keys() | CELL.keys() | FLAGS.keys()
UNSAFE = {W+x for x in ("tblpPr bidiVisual gridBefore gridAfter vMerge hMerge gridSpan tblPrEx "
          "sdt altChunk permStart permEnd customXml textDirection ins del moveFrom moveTo "
          "trPrChange tblPrChange tcPrChange").split()}


def valid(key,value):
    if key=="header_rows":
        return type(value) is int and 0<=value<=32766
    if key=="allow_break_across_pages":
        return type(value) is bool
    return key in TABLE.keys() | CELL.keys() and attributes._number(value,20,0,1584)


def _regular(t):
    # A physical coordinate cannot stand for two cells, a skipped grid position,
    # or a nested table. Don't reorder or reconstruct an irregular grid.
    rows = t.findall(W+"tr")
    grids = t.findall(W+"tblGrid")
    if (len(t.findall(W+"tblPr"))>1 or len(grids)!=1 or not rows or
            any(n.tag not in (W+"tblPr",W+"tblGrid",W+"tr") for n in t) or
            any(n.tag in UNSAFE or (n.tag==W+"tbl" and n is not t) for n in t.iter())):
        return False
    count = len(grids[0].findall(W+"gridCol"))
    return count>0 and all(len(row.findall(W+"tc"))==count and len(row.findall(W+"trPr"))<=1
                           and all(c.tag in (W+"tc",W+"trPr") for c in row) and
                           all(len(c.findall(W+"tcPr"))<=1 for c in row.findall(W+"tc")) for row in rows)


def _edges(pr,tag,*,logical=False):
    if pr is None or not pr.findall(W+tag):
        return {}
    parents = pr.findall(W+tag)
    if len(parents)!=1 or parents[0].attrib:
        return None
    # Writer can serialize all four edges using start/end. Do not merge
    # partial or competing representations, even for a read-only check.
    aliases={}
    if logical and {n.tag for n in parents[0]}=={W+s for s in ("top","start","bottom","end")}:
        aliases={W+"start":W+"left",W+"end":W+"right"}
    result = {}
    for node in parents[0]:
        name=aliases.get(node.tag,node.tag)
        if (name not in {W+s for s in SIDES} or name in result or len(node)
                or set(node.attrib)!={W+"type",W+"w"} or node.get(W+"type")!="dxa"):
            return None
        val = node.get(W+"w","")
        if not val.isascii() or not val.isdecimal() or len(val)>8 or int(val)>31680:
            return None
        result[name] = int(val)/20
    return result


def _flags(rows):
    for key,tag in FLAGS.items():
        states,reason = [],None
        for row in rows:
            nodes = row.findall(W+"trPr/"+W+tag)
            if (len(nodes)>1 or nodes and (len(nodes[0]) or set(nodes[0].attrib)-{W+"val"}
                                          or attributes.flag(nodes[0]) is None)):
                reason = "unsupported"
                break
            states.append(attributes.flag(nodes[0]) if nodes else None)
        direct = any(v is not None for v in states)
        if key=="header_rows":
            value = sum(v is True for v in states)
            if not all(states[:value]) or value==len(rows):
                reason = "unsupported"
        else:
            value = not any(states)
            if not value and not all(states):
                reason = "mixed"
        yield key,value,direct,reason


def inspect(styles,t,target,rule,*,logical=False):
    cell = "row" in target
    keys = set(CELL) if cell else TABLE.keys() | FLAGS.keys()
    if not _regular(t):
        return {},keys,{},None
    rows = t.findall(W+"tr")
    tp = t.find(W+"tblPr")
    style = _at(tp,"tblStyle") or styles._defaults.get("table")
    chain = styles._chain("table",style)
    if (("table",style) in styles._incomplete or
            (tp is not None and len(tp.findall(W+"tblStyle"))>1) or
            any(next(n.iter(W+"bidiVisual",W+"tblpPr"),None) is not None for _,n in chain)):
        return {},keys,{},None
    conditional = {c.tag for _,sty in chain for n in sty.findall(W+"tblStylePr") for c in n.iter()}
    values,blocked,origins = {},set(),{}
    if logical:
        logical=all(next(n.iter(W+"bidi",W+"rtl",W+"textDirection"),None) is None
                    for n in [t]+[s for _,s in chain])
    margins = _edges(tp,"tblCellMar",logical=logical)
    if margins is None or {W+"tcMar",W+"tblCellMar"} & conditional:
        blocked.update(CELL if cell else TABLE)
    if cell:
        if target["row"]>len(rows):
            raise ValueError("单元格行号越界 / Row out of range")
        cells = rows[target["row"]-1].findall(W+"tc")
        if target["cell"]>len(cells):
            raise ValueError("单元格列号越界 / Cell out of range")
        owner = cells[target["cell"]-1]
        edges = _edges(owner.find(W+"tcPr"),"tcMar",logical=logical)
        if edges is None:
            blocked.update(CELL)
        for key,side in CELL.items():
            if edges and W+side in edges:
                values[key],origins[key] = edges[W+side],["direct"]
            elif margins and W+side in margins:
                # Do not mistake an equal inherited value for a cell override.
                origins[key] = ["table"]
            else:
                origins[key] = ["inherited"]
    else:
        owner = t
        for key,side in TABLE.items():
            if margins and W+side in margins:
                values[key],origins[key] = margins[W+side],["direct"]
        for key,actual,direct,reason in _flags(rows):
            tag = W+FLAGS[key]
            if (reason or any(next(n.iter(tag),None) is not None for _,n in chain)
                    or (key=="header_rows" and rule.get(key,0)>=len(rows))):
                blocked.add(key)
            values[key],origins[key] = actual,["direct" if direct else "default"]
    if logical:
        box=owner.find(W+"tcPr/"+W+"tcMar" if cell else W+"tblPr/"+W+"tblCellMar")
        if box is not None and box.find(W+"start") is not None:
            for key in (CELL if cell else TABLE):
                if key in values and key not in blocked:
                    origins[key].append("start_end")
    return values,blocked,origins,owner


def write(root,target,owner,changes):
    cell = "row" in target
    keys = CELL if cell else TABLE
    for key,side in keys.items():
        if key not in changes:
            continue
        pr = tables._prop(owner,"tcPr" if cell else "tblPr")
        box = tables._prop(pr, "tcMar" if cell else "tblCellMar")
        edge = attributes._ensure(box,side)
        edge.set(W+"type","dxa")
        edge.set(W+"w",str(round(changes[key]*20)))
    options = {}
    if "allow_break_across_pages" in changes:
        options["cant_split"] = not changes["allow_break_across_pages"]
    if "header_rows" in changes:
        options["headers"] = changes["header_rows"]
    if options:
        def verify(code,loc,have,goal,status,*args,**kwargs):
            if code!="TBL.span" and status not in ("通过","已修复"):
                raise ValueError("表格专项拒绝修改 / Row flags not safe")
        tables.flags(root, {"apply":True,"tables":{str(target["table"]):options}}, verify)
