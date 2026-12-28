"""Explicit Unicode ranges in plain top-level paragraphs. Never edit field results."""
from copy import deepcopy
import re
import unicodedata

from . import attributes
from .package import W
from .styles import _at, _runs_in_fields
from .stylevalues import ENUMS, _ensure

PAIRS = {"strike_mode": (("strike", "dstrike"), ("none", "single", "double")),
         "caps_mode": (("caps", "smallCaps"), ("normal", "all", "small"))}
MODES = {k: v[1] for k, v in PAIRS.items()}
MODES["script_mode"] = ("baseline", "superscript", "subscript")
COLORS = {"text_shading", "underline_color"}
KEYS = set(MODES) | COLORS | {"text_border"}
WIDTHS = (.5, .75, 1, 1.5, 2.25, 3, 4.5, 6)
SPACE = "{http://www.w3.org/XML/1998/namespace}space"
CITE = re.compile(r"[\[［【]\s*\d+(?:\s*[,，;；\-–—、]\s*\d+)*\s*[\]］】]")
PROTECTED = "vanish webHidden specVanish position rtl cs oMath rPrChange fitText eastAsianLayout".split()


def valid(key, value):
    if key=="text_border":
        return value=="none" or (isinstance(value,dict)
                and set(value)=={"style","color","width_pt","space_pt"} and value["style"]=="single"
                and type(value["width_pt"]) in (float,int) and value["width_pt"] in WIDTHS
                and type(value["space_pt"]) is int and 0<=value["space_pt"]<=31
                and attributes._rgb(value["color"]))
    if key in MODES:
        return value in MODES[key]
    return key in COLORS and (attributes._rgb(value) or value == "auto")


def _border(node):
    if len(node) or set(node.attrib)-{W+k for k in ("val","sz","space","color")}:
        return None
    style=node.get(W+"val")
    if style in ("nil","none") and len(node.attrib)==1:
        return "none"
    size,gap=node.get(W+"sz",""),node.get(W+"space","0")
    if not all(v.isascii() and v.isdecimal() and len(v)<=3 for v in (size,gap)):
        return None
    result=dict(style=style,color=node.get(W+"color","").upper(),
                width_pt=int(size)/8,space_pt=int(gap))
    return result if valid("text_border",result) else None


def _boundary(text, i):
    if i in (0, len(text)):
        return True
    ch = text[i]
    return not (unicodedata.category(ch).startswith("M") or "\u200d" in text[i-1:i+1]
                or "\U0001f3fb" <= ch <= "\U0001f3ff"
                or "\U0001f1e6" <= ch <= "\U0001f1ff"
                or unicodedata.combining(text[i-1]) == 9)


def _slices(styles, p, start, end):
    root = p.getroottree().getroot()
    if root not in styles._fields:
        styles._fields[root] = _runs_in_fields(root)
    if (styles.incomplete(p) or any(n.tag not in (W+"pPr", W+"r", W+"proofErr") for n in p)
            or next(p.iter(W+"sectPr", W+"framePr", W+"pPrChange"),None) is not None):
        return []
    text, pieces, i = [], [], 0
    for r in p.findall(W+"r"):
        if (r in styles._fields[root] or len(r.findall(W+"rPr")) > 1
                or any(n.tag not in (W+"rPr", W+"t") for n in r)
                or len(r.findall(W+"t")) != 1):
            return []
        t = r.find(W+"t")
        if len(t) or set(t.attrib) - {SPACE} or t.get(SPACE) not in (None,"preserve","default"):
            return []
        s = t.text or ""
        text.append(s)
        if i < end and i + len(s) > start and s:
            if (start>i or end<i+len(s)) and s.strip()!=s and t.get(SPACE)!="preserve":
                return []
            pieces.append((r, max(start-i, 0), min(len(s), end-i)))
        i += len(s)
    text = "".join(text)
    if end > len(text):
        raise ValueError("文字选区越界 / Text range exceeds paragraph")
    if (not text[start:end].strip() or not all(_boundary(text, n) for n in (start,end))
            or any(m.start() < end and m.end() > start for m in CITE.finditer(text))):
        return []
    return pieces


def _layers(styles, p, run):
    default = styles.default_rp
    if default is not None:
        yield "docDefaults", default, False
    for kind, chain in (("paragraph", styles._paragraph_styles(p)),
                        ("character", styles._chain("character", _at(run.find(W+"rPr"), "rStyle")))):
        for _, style in reversed(chain):
            rp = style.find(W+"rPr")
            if rp is not None:
                yield kind, rp, True
    rp = run.find(W+"rPr")
    if rp is not None:
        yield "direct", rp, False


def _read(styles, p, r):
    origins, bad, flags, inherited = {}, set(), {}, {}
    values = {"script_mode":"baseline","text_border":"none"}
    underline = shade = None
    for source, node, toggle in _layers(styles,p,r):
        if (any(node.find(W+k) is not None for k in PROTECTED) or
                len(node.findall(W+"rStyle")) > 1):
            return {}, KEYS.copy(), {}, {}
        for key,(names,_) in PAIRS.items():
            if sum(len(node.findall(W+k)) for k in names)>1:
                bad.add(key)
            for tag in names:
                elt = node.find(W+tag)
                if elt is None:
                    continue
                state = attributes.flag(elt)
                if state is None or len(elt) or set(elt.attrib)-{W+"val"}:
                    bad.add(key)
                    continue
                if toggle and tag != "dstrike":
                    state = flags.get(tag,False) ^ state
                flags[tag] = state
                if source != "direct":
                    inherited[tag] = state
                origins[key] = source
        for key,tag in (("script_mode","vertAlign"), ("text_shading","shd"), ("underline_color","u"),
                        ("text_border","bdr")):
            nodes = node.findall(W+tag)
            if not nodes:
                continue
            if len(nodes)!=1 or len(nodes[0]):
                bad.add(key)
            elt = nodes[0]
            origins[key] = source
            if key=="script_mode":
                val = elt.get(W+"val")
                if not valid(key,val) or set(elt.attrib)-{W+"val"}:
                    bad.add(key)
                else:
                    values[key] = val
            elif key=="text_border":
                border=_border(elt)
                if border is None:
                    bad.add(key)
                else:
                    values[key]=border
            elif key=="text_shading":
                shade = elt
            else:
                underline = elt
        if (node.find(W+"highlight") is not None and _at(node,"highlight")!="none"):
            bad.add("text_shading")
    for key,(tags,states) in PAIRS.items():
        a,b = (flags.get(t,False) for t in tags)
        if a and b:
            bad.add(key)
        values[key] = states[1 if a else 2 if b else 0]
    if shade is not None:
        try:
            color = attributes._read("text_shading", shade)
            if color=="AUTO":
                color = "auto"
            if not valid("text_shading",color):
                bad.add("text_shading")
            else:
                values["text_shading"] = color
        except ValueError:
            bad.add("text_shading")
    if (underline is None or underline.get(W+"val") not in ENUMS["underline"]-{"none"}
            or set(underline.attrib)-{W+"val",W+"color"}):
        bad.add("underline_color")
    else:
        color = underline.get(W+"color")
        if color is not None:
            if valid("underline_color",color):
                values["underline_color"] = color if color=="auto" else color.upper()
            else:
                bad.add("underline_color")
    return values,bad,origins,dict(inherited=inherited,underline=underline)


def inspect(styles,p,start,end,rule):
    """Consensus per selected key. A mixed selection is never flattened."""
    spans = _slices(styles,p,start,end)
    if not spans:
        return {},KEYS.copy(),{},[]
    observed, origins, bad, edits = {}, {}, set(), []
    for r,a,b in spans:
        values,blocked,source,context = _read(styles,p,r)
        bad.update(blocked)
        for key in KEYS:
            val = values.get(key)
            if key in observed and observed[key] != val:
                bad.add(key)
            observed[key] = val
            origins.setdefault(key,set()).add(source.get(key,"default"))
        for key,(tags,states) in PAIRS.items():
            if key in rule and rule[key]!=states[0]:
                opposite = tags[2-states.index(rule[key])]
                if context.get("inherited",{}).get(opposite):
                    bad.add(key)
        edits.append((r,a,b,context))
    return observed,bad,{k:sorted(v) for k,v in origins.items()},edits


def _piece(r,a,b):
    text = r.find(W+"t").text
    if a==0 and b==len(text):
        return r
    parent = r.getparent()
    index = parent.index(r)
    # Splitting a run may turn an interior space into a leading or trailing one.
    for x,y in ((0,a),(a,b),(b,len(text))):
        if x==y:
            continue
        part = deepcopy(r)
        t = part.find(W+"t")
        t.text = text[x:y]
        if t.text[0].isspace() or t.text[-1].isspace():
            t.set(SPACE,"preserve")
        if x==a:
            selected = part
        parent.insert(index,part)
        index += 1
    parent.remove(r)
    return selected


def write(edits,changes):
    for r,a,b,context in edits:
        rp = _ensure(_piece(r,a,b),"rPr")
        for key,goal in changes.items():
            if key in PAIRS:
                tags,states = PAIRS[key]
                for tag in tags:
                    for prop in rp.findall(W+tag):
                        rp.remove(prop)
                if goal==states[0]:
                    for tag in tags:
                        if context["inherited"].get(tag):
                            _ensure(rp,tag).set(W+"val","0")
                else:
                    _ensure(rp,tags[states.index(goal)-1]).set(W+"val","1")
            elif key=="script_mode":
                _ensure(rp,"vertAlign").set(W+"val",goal)
            elif key=="underline_color":
                u = _ensure(rp,"u")
                u.set(W+"val",context["underline"].get(W+"val"))
                u.set(W+"color",goal)
            elif key=="text_shading":
                shd = _ensure(rp,"shd")
                shd.set(W+"val","clear")
                shd.set(W+"fill",goal)
            elif key=="text_border":
                border = _ensure(rp,"bdr")
                border.attrib.clear()
                border.set(W+"val","none" if goal=="none" else "single")
                if goal!="none":
                    for attr,val in (("color",goal["color"]),("sz",round(goal["width_pt"]*8)),
                                     ("space",goal["space_pt"])):
                        border.set(W+attr,str(val))


def fingerprint(p,ranges,styles):
    """Ignore authorized properties only on the corresponding span of each run."""
    from .package import xml
    pos = 0
    result = [tuple(sorted(p.attrib.items()))]
    cuts = sorted({v for a,b,_ in ranges for v in (a,b)})
    for r in p:
        if r.tag!=W+"r":
            result.append(xml(r))
            continue
        t = r.find(W+"t")
        if (t is None or not t.text or len(r.findall(W+"t"))!=1 or
                any(n.tag not in (W+"rPr", W+"t") for n in r)):
            result.append(xml(r))
            continue
        end = pos + len(t.text)
        points = [pos]+[v for v in cuts if pos<v<end]+[end]
        for a,b in zip(points,points[1:]):
            skip = set()
            for left,right,key in ranges:
                if left<=a and right>=b:
                    skip.update(PAIRS[key][0] if key in PAIRS else
                                [{"script_mode":"vertAlign","text_shading":"shd","underline_color":"u",
                                  "text_border":"bdr"}[key]])
            pr = r.find(W+"rPr")
            keep = tuple(xml(n) for n in pr if n.tag not in {W+s for s in skip}) if pr is not None else ()
            underline=None
            if "u" in skip:
                u=_read(styles,p,r)[3].get("underline")
                underline=u.get(W+"val") if u is not None else None
            result.append((tuple(sorted(r.attrib.items())),t.text[a-pos:b-pos],keep,underline))
        pos = end
    return result
