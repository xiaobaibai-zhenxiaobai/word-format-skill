"""Observe fonts and layout risks without assuming a phone or a second renderer."""
from collections import Counter, defaultdict
from contextlib import closing
import re
from unicodedata import normalize
from . import attributes, layout as page_layout, proof, report
from .package import W, parse
from .styles import Styles, _bool

EAST = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uf900-\ufaff\U00020000-\U000323af]")
ALIASES = {"宋体":"simsun","新宋体":"nsimsun","黑体":"simhei","楷体":"kaiti",
           "仿宋":"fangsong","微软雅黑":"microsoftyahei","等线":"dengxian",
           "华文行楷":"stxingkai","华文细黑":"stxihei","华文新魏":"stxinwei",
           "华文宋体":"stsong","华文楷体":"stkaiti","华文中宋":"stzhongsong",
           "华文仿宋":"stfangsong","华文隶书":"stliti","华文琥珀":"sthupo","华文彩云":"stcaiyun",
           "細明體":"mingliu","新細明體":"pmingliu","微軟正黑體":"microsoftjhenghei",
           "隶书":"lisu","幼圆":"youyuan","맑은고딕":"malgungothic",
           "ms明朝":"msmincho","msp明朝":"mspmincho","msゴシック":"msgothic","mspゴシック":"mspgothic",
           "游明朝":"yumincho","游ゴシック":"yugothic","メイリオ":"meiryo"}
VARIANT = re.compile(r"(?:ps)?(?:bolditalic|boldoblique|bold|italic|oblique|regular|normal|roman)?(?:mt)?$")


def family(name):
    """A small alias set and common PostScript suffixes, never substring matching."""
    key = proof._font_key(normalize("NFKC",name)).replace("-","").replace(",","")
    key = ALIASES.get(key,key)
    # Preserve the family name 'Times New Roman' when removing PS/MT.
    if key.startswith("timesnewroman"):
        return "timesnewroman"+VARIANT.sub("",key[len("timesnewroman"):])
    key = VARIANT.sub("",key) or key
    return ALIASES.get(key,key)


def _declared(parts,root):
    styles = Styles(parts)
    names,unresolved = set(),Counter()
    east = 0
    for p in root.iter(W+"p"):
        if styles.incomplete(p):
            unresolved["incomplete_styles"] += 1
            continue
        _,runs = styles._trace(p)
        for run,trace,_ in runs:
            s = "".join(t.text or "" for t in run.findall(W+"t"))
            slots = []
            if EAST.search(s):
                east += 1
                slots.append("font_east_asia")
            if re.search("[A-Za-z]",s):
                slots.append("font_latin")
            if re.search(r"[\u00c0-\u02af\u0370-\u052f]",s):
                slots.append("font_high_ansi")
            for k in slots:
                name = trace.get(k,(None,))[0]
                if name and not name.startswith("+") and len(name)<=128:
                    names.add(name)
                else:
                    unresolved[k] += 1
    embedded = 0
    if "word/fontTable.xml" in parts:
        ft = parse(parts["word/fontTable.xml"])
        embedded = sum(1 for n in ft.iter() if n.tag in {
            W+"embedRegular",W+"embedBold",W+"embedItalic",W+"embedBoldItalic"})
    return dict(requested=sorted(names),unresolved=dict(unresolved),east_asian_runs=east,
                font_embedding_references=embedded,
                font_parts=sum(k.startswith("word/fonts/") for k in parts))


def _pdf_fonts(path):
    pdf,_ = proof._libraries()
    fonts,unknown = defaultdict(set),set()
    pages,east = 0,0
    with proof._pdf(path) as doc:
        for n in range(len(doc)):
            pages += 1
            with closing(doc[n]) as page, closing(page.get_textpage()) as tp:
                if EAST.search(tp.get_text_bounded()):
                    east += 1
                for obj in page.get_objects(filter=[pdf.raw.FPDF_PAGEOBJ_TEXT],max_depth=8):
                    try:
                        font = obj.get_font()
                        name = font.get_base_name()
                        embedded = font.is_embedded
                        if not name or len(name)>160 or type(embedded) is not bool:
                            unknown.add(n+1)
                            continue
                        fonts["embedded" if embedded else "unembedded"].add(
                            re.sub(r"^[A-Z]{6}\+", "", name))
                    except (AttributeError,ValueError,pdf.PdfiumError):
                        unknown.add(n+1)
    return dict(pages=pages,east_asian_pages=east,embedded=sorted(fonts["embedded"]),
                unembedded=sorted(fonts["unembedded"]),unknown_pages=sorted(unknown))


def _layout(root):
    risks = {}
    for key,tag in (("fixed_row_height","trHeight"),("exact_lines","spacing"),("text_boxes","txbxContent"),
                    ("columns","cols"),("floating_tables","tblpPr")):
        nodes = root.iter(W+tag)
        if key=="fixed_row_height":
            count = sum(n.get(W+"hRule")=="exact" for n in nodes)
        elif key=="exact_lines":
            count = sum(n.get(W+"lineRule")=="exact" for n in nodes)
        elif key=="columns":
            count = sum(n.get(W+"num","1")!="1" or len(n)>1 for n in nodes)
        else:
            count = sum(1 for _ in nodes)
        if count:
            risks[key] = count
    anchors = sum(1 for _ in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}anchor"))
    if anchors:
        risks["floating_drawings"] = anchors
    return risks


def _proofing_styles(parts,root):
    """Count directly used custom styles. A PDF cannot test a spelling checker."""
    if "word/styles.xml" not in parts:
        return 0
    used={(n.tag,n.get(W+"val")) for n in root.iter(W+"pStyle",W+"rStyle")}
    if not used:
        return 0
    count=0
    for s in parse(parts["word/styles.xml"]).findall(W+"style"):
        kind={"paragraph":"pStyle","character":"rStyle"}.get(s.get(W+"type"))
        if (kind and _bool(s.get(W+"customStyle","0")) is True
                and (W+kind,s.get(W+"styleId")) in used
                and any(attributes.flag(n) is True for n in s.findall(W+"rPr/"+W+"noProof"))):
            count+=1
    return count


def inspect(parts,root,pdf,renderer,checks):
    declared = _declared(parts,root)
    actual = _pdf_fonts(pdf)
    observed = {family(v) for v in actual["embedded"]+actual["unembedded"]}
    missing = [v for v in declared["requested"] if family(v) not in observed]
    glyphs = [c["page"] for c in checks if c["code"]=="VIS.glyphs"]
    layout = _layout(root)
    evidence = dict(renderer=renderer,docx=declared,pdf=actual,absent_families=missing,
                    glyph_review_pages=glyphs,layout_risks=layout,
                    scope="main story ordinary runs and PDF text objects",mobile="not_tested",
                    second_engine="not_tested")
    def finding(code,status,have,goal,detail):
        checks.append(report.record("compatibility","PORT."+code,"DOCX / PDF",status,have,goal,detail))
    if renderer=="libreoffice":
        defaults=[i for i,t in enumerate(root.find(W+"body").findall(W+"tbl"),1)
                  if t.find(W+"tblPr/"+W+"tblCellMar") is not None]
        if defaults:
            evidence["table_defaults_requiring_resave_review"]=defaults
            finding("table_defaults","待复核",defaults,"check after Writer resave",
                    "Writer 另存可能把表格默认边距写到单元格。保留原 DOCX，另存后逐格复查。")
        all_sections=page_layout.sections(root)
        sections=[i for i,sec in enumerate(all_sections,1)
                  if any(n.get(W+"val")!="top" for n in sec.findall(W+"vAlign"))]
        if sections:
            evidence["sections_requiring_alignment_review"]=sections
            finding("vertical_alignment","待复核",sections,"check section alignment",
                    "请逐节核对页面垂直对齐。Writer 可能将内容排到页顶，页数相同也会发生偏移。")
        numbering=[tuple(tuple(sorted(n.attrib.items())) for n in sec.findall(W+"lnNumType"))
                   for sec in all_sections]
        transitions=[i for i,(a,b) in enumerate(zip(numbering,numbering[1:]),2) if a!=b]
        if transitions:
            evidence["line_numbering_transitions"]=transitions
            finding("line_numbers","待复核",transitions,"check line numbering across sections",
                    "下列节的行号设置与前一节不同。Writer 可能把行号延续到其他节，请核对分节处两侧的页边。")
    proofing=_proofing_styles(parts,root)
    if proofing:
        evidence.update(custom_styles_with_disabled_proofing=proofing,proofing_verification="not_tested")
        finding("proofing","待复核",proofing,"verify in editor",
                "文档使用了关闭校对的自定义样式。请在目标编辑器中核对拼写和语法设置，PDF 无法验证。")
    status = ("待复核" if actual["unembedded"] else
              "未实测" if actual["unknown_pages"] or not actual["embedded"] else "通过")
    finding("embedded",status,dict(unembedded=actual["unembedded"],unknown_pages=actual["unknown_pages"],
                                   embedded_count=len(actual["embedded"])),
            "embedded fonts","核对 PDF 文字对象的字体嵌入，转曲、图片与受限字体需另查。")
    status = ("待复核" if missing else "未实测" if not declared["requested"] or not observed else "通过")
    finding("families",status,missing,"requested families",
            "按普通文字的样式和主题核对字体族，别名或转曲可能影响结果，局部替代需目视确认。")
    if declared["unresolved"]:
        finding("unresolved","待复核",declared["unresolved"],"resolved",
                "存在未解析的样式或字体，核对原稿与校样。")
    if declared["east_asian_runs"] and not actual["east_asian_pages"]:
        finding("east_asian","待复核",0,"East Asian text",
                "原稿有东亚文字，校样未提取到对应文字，请确认字形。")
    if layout:
        finding("layout","待复核" if layout.keys()-{"exact_lines"} else "未适用",layout,
                "visual review","复核浮动对象、固定高度、分栏或固定行距，实际显示依赖字体与排版环境。")
    return evidence
