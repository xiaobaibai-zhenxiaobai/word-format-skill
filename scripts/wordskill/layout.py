"""Read page geometry by section. Geometry writes need an explicit switch."""
from .package import W
from lxml import etree as ET

PAGE_KEYS = {k+"_mm" for k in ("width","height","top","bottom","left","right","header","footer","gutter")} | {"orientation"}
ORDER = "headerReference footerReference footnotePr endnotePr type pgSz pgMar paperSrc pgBorders lnNumType pgNumType cols formProt vAlign noEndnote titlePg textDirection bidi rtlGutter docGrid printerSettings sectPrChange".split()
TWIPS = 1440 / 25.4


def sections(root):
    return root.xpath("./w:body/w:p/w:pPr/w:sectPr | ./w:body/w:sectPr", namespaces={"w":W[1:-1]})


def sample(section):
    values = {}
    for prop, fields in (("pgSz",{"width":"w","height":"h"}),("pgMar",{t:t for t in "top bottom left right header footer gutter".split()})):
        e = section.find(W+prop)
        if e is None:
            continue
        for name,key in fields.items():
            raw = e.get(W+key)
            if raw is not None and raw.lstrip("-").isdigit():
                values[name+"_mm"] = round(int(raw)/TWIPS,3)
        if prop=="pgSz":
            values["orientation"] = e.get(W+"orient","portrait")
    return values


def validate_page(rules):
    if not isinstance(rules,dict) or set(rules)-PAGE_KEYS:
        raise ValueError("页面参数错误，尺寸和边距以 _mm 结尾")
    for key, v in rules.items():
        if key=="orientation":
            if v not in ("portrait","landscape"):
                raise ValueError("未知纸张方向")
        elif type(v) not in (int,float) or not (0 <= v <= 558.8):
            raise ValueError("页面尺寸或边距超出范围，请核对 "+key)
    width, height = rules.get("width_mm"), rules.get("height_mm")
    if width is not None and width <= sum(rules.get(k+"_mm",0) for k in ("left","right","gutter")):
        raise ValueError("左右边距和装订线大于可用纸宽")
    if height is not None and height <= sum(rules.get(k+"_mm",0) for k in ("top","bottom")):
        raise ValueError("上下边距大于可用纸高")
    if width and height and width != height and "orientation" in rules and (width>height)!=(rules["orientation"]=="landscape"):
        raise ValueError("纸张方向与宽高冲突，请同时指定正确尺寸")


def check_writers(pages, sections_plan):
    """Both writers target the same OOXML. Compare physical values in twips."""
    if sections_plan.get("break_before"):
        raise ValueError("分节会改变节号，请先分节并复查，再用 --layout")
    for index, spec in sections_plan.get("sections", {}).items():
        page = pages.get("all", pages.get(index, {}))
        proposed = {k+"_mm":v*10 for k,v in spec.get("margins_cm", {}).items()}
        if "size_cm" in spec:
            w,h = (round(n*10*TWIPS) for n in spec["size_cm"])
            orientation = spec.get("orientation","landscape" if w>h else "portrait")
            if (w>h) != (orientation=="landscape"):
                w,h = h,w
            proposed.update(width_mm=w/TWIPS,height_mm=h/TWIPS,orientation=orientation)
        elif "orientation" in spec:
            proposed["orientation"] = spec["orientation"]
            if ("width_mm" in page or "height_mm" in page) and "orientation" not in page:
                raise ValueError(f"第 {index} 节方向可能交换页面宽高，请统一指定尺寸与方向")
        for key in sorted(page.keys() & proposed.keys()):
            a,b = page[key],proposed[key]
            if key != "orientation":
                a,b = round(a*TWIPS),round(b*TWIPS)
            if a != b:
                raise ValueError(f"第 {index} 节 {key} 的页面规则与分节计划冲突，请统一后重试")


def put(section, rule):
    validate_page({**sample(section), **rule})
    for key, value in rule.items():
        tag = "pgSz" if key in ("width_mm","height_mm","orientation") else "pgMar"
        element = section.find(W+tag)
        if element is None:
            required = {"width_mm","height_mm"} if tag=="pgSz" else PAGE_KEYS-{"width_mm","height_mm","orientation"}
            if not required<=rule.keys():
                raise ValueError("原稿缺少页面属性，需提供完整尺寸或全部边距")
            element = ET.Element(W+tag)
            following = {W+k for k in ORDER[ORDER.index(tag)+1:]}
            section.insert(next((i for i,e in enumerate(section) if e.tag in following), len(section)),element)
        name = {"width_mm":"w","height_mm":"h","orientation":"orient"}.get(key,key[:-3])
        element.set(W+name,str(value if name=="orient" else round(value*TWIPS)))


def check(root, rule, apply=False, match=False):
    if not rule:
        return []
    targets = sections(root)
    rows = []
    if not targets or ("all" not in rule and len(targets)!=len(rule)) or (len(targets)>1 and not match):
        return [dict(module="page",code="section-map",location="全文",status="待复核",
                     actual=len(targets),expected=len(rule),detail="多节须核对顺序并使用 --match-sections，节数不一致时禁止套用")]
    for i,s in enumerate(targets,1):
        expected = rule.get("all",rule.get(str(i),{}))
        have = sample(s)
        delta = {k:v for k,v in expected.items() if k not in have or (
            have[k]!=v if k=="orientation" else abs(have[k]-v)>0.02)}
        if delta and apply:
            put(s,expected)
        for k,v in delta.items():
            rows.append(dict(module="page",code="page."+k,location=f"第 {i} 节",status="已修复" if apply else "不符合",
                             actual=have.get(k,"未指定"),expected=v,detail="页面几何属性，写入需要 --layout"))
        if not delta:
            rows.append(dict(module="page",code="page.geometry",location=f"第 {i} 节",status="通过" if expected else "未实测",
                             actual=len(expected),expected=len(expected),detail="已核对的几何参数数目"))
    return rows
