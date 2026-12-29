"""Reusable named rules, applied only at an independently bound selection."""
from collections import defaultdict
from copy import deepcopy
import re
from shutil import copyfile

from . import selected_tables as table, selected_text as text, selected_options as options
from .package import W, MAIN, blockers, guard, parse, read_package, write_parts, sha, xml
from .roles import classify, LOCKED
from .styles import Styles

KEYS = text.KEYS | table.KEYS | options.KEYS
BASE_KEYS = (text.KEYS-{"text_border"}) | table.KEYS
GROUPS = {"paragraph":text.KEYS, "table":table.TABLE.keys() | table.FLAGS.keys(),
          "cell":set(table.CELL), **options.GROUPS}
_SPACING_REVIEW = "保留原段距。请核对段落保护、样式继承和自动段距设置。"
_REVIEW = {
    "text_border":"保留原边框。请核对文字选区、边框线型、颜色、宽度和间距。",
    "before_auto":_SPACING_REVIEW, "after_auto":_SPACING_REVIEW,
    "suppress_line_numbers":"保留行号设置。请核对本节是否启用了行号、段落保护和继承来源。",
    "page_vertical_align":"保留页面对齐。请核对分节方式、相邻连续节、文字方向和分栏。",
    "style_no_proof":"保留校对设置。请核对样式继承、所有使用位置和局部覆盖。",
}
WORD_PROPERTIES = {
    "Font.StrikeThrough":["strike_mode","single"], "Font.DoubleStrikeThrough":["strike_mode","double"],
    "Font.Superscript":["script_mode","superscript"], "Font.Subscript":["script_mode","subscript"],
    "Font.AllCaps":["caps_mode","all"], "Font.SmallCaps":["caps_mode","small"],
    "Font.UnderlineColor":["underline_color"], "Font.Shading":["text_shading"],
    "Font.Borders":["text_border"], "ParagraphFormat.SpaceAfterAuto":["after_auto"],
    "ParagraphFormat.SpaceBeforeAuto":["before_auto"], "ParagraphFormat.NoLineNumber":["suppress_line_numbers"],
    "PageSetup.VerticalAlignment":["page_vertical_align"], "Style.NoProofing":["style_no_proof"],
    "Row.HeadingFormat":["header_rows"], "Row.AllowBreakAcrossPages":["allow_break_across_pages"],
    **{f"{kind}.{side.title()}Padding":[f"{kind.lower()}_padding_{side}_pt"]
       for kind in ("Table","Cell") for side in table.SIDES}}


def _name(value):
    return isinstance(value,str) and re.fullmatch(r"[\w-]{1,48}",value)


def validate(rules):
    if not isinstance(rules,dict) or not rules or len(rules)>1000:
        raise ValueError("focus 需要 1 至 1000 个具名规则 / Expected named focus rules")
    for name,rule in rules.items():
        if (not _name(name) or not isinstance(rule,dict) or not rule
                or not any(rule.keys()<=group for group in GROUPS.values())
                or any(not (text.valid(k,v) or table.valid(k,v) or options.valid(k,v)) for k,v in rule.items())):
            raise ValueError("无效或混合的选区规则 / Invalid focus rule: "+str(name))


def targets(plan,digest):
    if (not isinstance(plan,dict) or set(plan)!={"source_sha256","targets"}
            or plan["source_sha256"]!=digest or not isinstance(plan["targets"],dict)
            or not 1<=len(plan["targets"])<=1000):
        raise ValueError("选区与文档不匹配 / Use a nonempty focus-map.json bound to this source")
    spans,seen = defaultdict(list),set()
    for key,t in plan["targets"].items():
        if _name(key) and isinstance(t,dict) and t.keys() & options.GROUPS.keys():
            coord=options.identity(t)
            if coord in seen:
                raise ValueError("选区重复 / Duplicate selection")
            seen.add(coord)
            continue
        if (not _name(key) or not isinstance(t,dict) or set(t) not in (
                {"paragraph","start","end"},{"table"},{"table","row","cell"})
                or any(type(v)!=int or v<(0 if k=="start" else 1) for k,v in t.items())):
            raise ValueError("选区无效 / Invalid target")
        if "paragraph" in t:
            spans[t["paragraph"]].append((t["start"],t["end"]))
        else:
            coord = tuple(sorted(t.items()))
            if coord in seen:
                raise ValueError("表格选区重复 / Duplicate table or cell")
            seen.add(coord)
    for ranges in spans.values():
        last = 0
        for a,b in sorted(ranges):
            if a<last or a>=b:
                raise ValueError("文字选区重叠或为空 / Empty or overlapping text ranges")
            last = b
    return plan["targets"]


def _kind(t):
    for key in options.GROUPS:
        if key in t:
            return key
    return "paragraph" if "paragraph" in t else "cell" if "cell" in t else "table"


def _protected_blocks(root):
    """Track crossing ranges by type and id. A middle paragraph may have no marks."""
    pairs = ("bookmark","commentRange","perm","moveFromRange","moveToRange",
             "customXmlInsRange","customXmlDelRange","customXmlMoveFromRange","customXmlMoveToRange")
    tags = {W+name+suffix:(name,delta) for name in pairs
            for suffix,delta in (("Start",1),("End",-1))}
    active = defaultdict(int)
    depth = 0
    protected = set()
    for block in root.find(W+"body"):
        if active or depth:
            protected.add(block)
        for node in block.iter(*tags,W+"fldChar"):
            protected.add(block)
            if node.tag==W+"fldChar":
                kind = node.get(W+"fldCharType")
                if kind=="begin":
                    depth += 1
                elif kind=="end":
                    depth = max(0,depth-1)
            else:
                name,delta = tags[node.tag]
                key = (name,node.get(W+"id"))
                active[key] += delta
                if active[key]<=0:
                    del active[key]
    return protected


class Selection:
    def __init__(self,parts,root,mapping):
        self.styles = Styles(parts)
        self.root = root
        self.rows = classify(root,self.styles,mapping)[0]
        self.tables = root.find(W+"body").findall(W+"tbl")
        self.protected = _protected_blocks(root)
        self.options = options.Scope(self,parts)
        self._horizontal = None

    def read(self,t,rule,*,audit_only=False):
        if _kind(t) in options.GROUPS:
            return self.options.inspect(t,audit_only=audit_only)
        if "paragraph" in t:
            if t["paragraph"]>len(self.rows):
                raise ValueError("段号越界 / Paragraph out of range")
            _,p,role,_ = self.rows[t["paragraph"]-1]
            if p in self.protected or role in LOCKED or role in ("ref","equation","inline"):
                return {},text.KEYS,{},None
            return text.inspect(self.styles,p,t["start"],t["end"],rule)
        if t["table"]>len(self.tables):
            raise ValueError("表号越界 / Table out of range")
        tbl = self.tables[t["table"]-1]
        if tbl in self.protected:
            return {},GROUPS[_kind(t)],{},None
        if audit_only and self._horizontal is None:
            self._horizontal=bool(self.options.sections) and all(
                options.horizontal_section(sec) for sec in self.options.sections)
        return table.inspect(self.styles,tbl,t,rule,logical=audit_only and self._horizontal)

    def observe(self,selection):
        rules,ev = {},{}
        for name,t in selection.items():
            have,bad,origins,_ = self.read(t,{})
            # Absent/default values do not authorize removal of an effect.
            sample = {k:v for k,v in have.items() if v is not None and k not in bad
                      and "default" not in origins.get(k,[])}
            ev[name] = dict(target=t,observed=have,origins=origins,limited=sorted(bad))
            if "style_id" in t:
                ev[name]["affected_paragraphs"]=self.options.usage[t["style_id"]]
            rules[name] = sample
        return rules,ev

    def learn(self,selection):
        rules,ev = self.observe(selection)
        for name,sample in rules.items():
            if not sample:
                raise ValueError("选区没有可学习的明确属性 / No safe explicit properties in "+name)
        validate(rules)
        return rules,ev

    def check(self,selection,rules,apply=False,*,audit_only=False):
        from .report import record
        if apply and audit_only:
            raise ValueError("Read-only selection cannot write.")
        records = []
        for name,rule in rules.items():
            t = selection[name]
            actual,limited,origins,context = self.read(t,rule,audit_only=audit_only)
            changes = {}
            for key,value in rule.items():
                goal = value.upper() if key in text.COLORS and value!="auto" else value
                if key=="text_border" and isinstance(value,dict):
                    goal=dict(value,color=value["color"].upper())
                current = actual.get(key)
                if key in limited:
                    if "table" in t:
                        message="保留表格。请核对保护范围、网格、边距单位、条件样式和行设置。"
                    else:
                        message=_REVIEW.get(key,"混合格式、特殊结构或缺少可见线型，保留原样")
                    status="待复核"
                elif current==goal:
                    status,message = "通过",""
                elif apply:
                    status,message = "已修复","已按选区写入并重读"
                    changes[key] = goal
                else:
                    status,message = "不符合","与规则不符"
                evidence=origins.get(key,[])
                if "start_end" in evidence:
                    message="按水平表格的起止侧核对所存边距。表级默认值与已有单元格实际边距应分别检查。"
                elif "horizontal_section" in evidence:
                    message="只核对显式水平节的垂直对齐设置，实际位置仍须对照校样。"
                loc = {"paragraph":"P{paragraph}[{start}:{end}]","table":"T{table}","cell":"T{table} R{row} C{cell}",
                       "paragraph_format":"P{paragraph_format}","section":"S{section}","style_id":"Style {style_id}"}[_kind(t)].format(**t)
                if "style_id" in t:
                    loc+=" P"+",".join(map(str,self.options.usage[t["style_id"]]))
                module="tables" if "table" in t else "page" if "section" in t else "styles"
                line = record(module,"focus."+key,
                              name+" / "+loc,status,current,goal,message)
                records.append(dict(line,role=name,origin=origins.get(key,[])))
            if changes:
                if _kind(t) in options.GROUPS:
                    self.options.write(t,context,changes)
                elif "paragraph" in t:
                    text.write(context,changes)
                else:
                    table.write(self.root,t,context,changes)
        return records


def _rules(profile,selection,only):
    stored = profile.get("focus",{})
    if selection.keys()-stored.keys() or only-KEYS:
        raise ValueError("选区名称或属性未定义 / Unknown selection or property")
    chosen = {}
    for name,t in selection.items():
        if not stored[name].keys()<=GROUPS[_kind(t)]:
            raise ValueError("选区类型不符 / Target type mismatch")
        rule = {k:v for k,v in stored[name].items() if not only or k in only}
        if rule:
            chosen[name] = rule
    if not chosen or only-set().union(*chosen.values()):
        raise ValueError("选区缺少所选规则 / Missing selected rule")
    return chosen


def _omit_table_edits(tree,selection,changed):
    """Remove only the authorized edges and row flags from a comparison copy."""
    tables=tree.find(W+"body").findall(W+"tbl")
    def omit(parent,path):
        if parent is None:
            return
        child=parent.find(W+path[0])
        if child is None:
            return
        if len(path)>1:
            omit(child,path[1:])
            if len(child) or child.attrib or child.text:
                return
        parent.remove(child)
    for c in changed:
        t=selection[c["role"]]
        if "table" not in t:
            continue
        tbl=tables[t["table"]-1]
        key=c["code"][6:]
        if key in table.CELL:
            row=tbl.findall(W+"tr")[t["row"]-1]
            cell=row.findall(W+"tc")[t["cell"]-1]
            omit(cell,("tcPr","tcMar",table.CELL[key]))
        elif key in table.TABLE:
            omit(tbl,("tblPr","tblCellMar",table.TABLE[key]))
        else:
            for row in tbl.findall(W+"tr"):
                omit(row,("trPr",table.FLAGS[key]))


def _guard(parts,root,selection,changed):
    """Use the existing strict package guard, normalizing only approved run splits."""
    original = parse(parts[MAIN])
    checked = deepcopy(root)
    if any(c["code"][6:] in options.KEYS for c in changed):
        for tree in (original,checked):
            options.omit(tree,selection,changed)
    before,after = (n.find(W+"body").findall(W+"p") for n in (original,checked))
    if len(before)!=len(after):
        raise ValueError("Paragraph count changed")
    ranges = defaultdict(list)
    for c in changed:
        t = selection[c["role"]]
        if "paragraph" in t:
            ranges[t["paragraph"]-1].append((t["start"],t["end"],c["code"][6:]))
    styles=Styles(parts) if ranges else None
    for index,allowed in ranges.items():
        if text.fingerprint(before[index],allowed,styles)!=text.fingerprint(after[index],allowed,styles):
            raise ValueError("选区以外内容变化 / Unexpected text or adjacent formatting changes")
        after[index].getparent().replace(after[index],deepcopy(before[index]))
    guard(parts,parts,original,checked,False)
    for tree in (original,checked):
        _omit_table_edits(tree,selection,changed)
    if xml(original)!=xml(checked):
        raise ValueError("选区之外的结构或属性变化 / Unexpected changes outside selection")


def process(args):
    from . import coverage, report, storage
    from .engine import mapping_for
    if (not args.profile or any(v is not None for v in (args.roles,args.cells,args.native))
            or any((args.layout,args.enable_native,args.all_checks,args.require_bound_plan,
                    args.match_sections,args.render,args.compare_pdf))):
        raise ValueError("--focus 需要独立的 --profile，不能混用整稿或原生操作 / Run focus separately")
    profile,_,rule_digest = storage.load_bundle(args.profile)
    parts,root,digest = read_package(args.source)
    mapping = mapping_for(args.map,digest)
    plan = storage.load_json(args.focus)
    selection = targets(plan,digest)
    only = {k.strip() for k in args.only.split(",")} if args.only is not None else set()
    rules = _rules(profile,selection,only)
    required = coverage.required(args.require_coverage)
    apply = args.command=="apply"
    if apply and (blockers(parts,root) or args.source.suffix.lower()!=".docx"):
        raise ValueError("请使用无保护、无签名、无修订的 DOCX 副本 / Protected input")
    changes = []
    new_digest = digest
    with storage.fresh_dir(args.out) as folder:
        if apply:
            selected = Selection(parts,root,mapping)
            changes = [r for r in selected.check(selection,rules,True)
                       if r["status"]=="已修复"]
            _guard(parts,root,selection,changes)
            out = folder/"formatted.docx"
            expected = dict(parts)
            if changes:
                if any(c["code"]!="focus.style_no_proof" for c in changes):
                    expected[MAIN] = xml(root)
                new_styles=selected.options.output_styles()
                if new_styles is not None:
                    expected[options.STYLES]=new_styles
                write_parts(out,expected.copy())
            else:
                copyfile(args.source,out)
            parts,root,new_digest = read_package(out)
            if parts!=expected or (not changes and new_digest!=digest):
                raise ValueError("保存后部件不符 / Saved package differs")
            storage.dump(folder/"result-focus.json",dict(plan,source_sha256=new_digest))
            if args.map:
                storage.dump(folder/"result-map.json",dict(mapping,source_sha256=new_digest))
        checks = Selection(parts,root,mapping).check(selection,rules,audit_only=not apply)
        states = {(c["role"],c["code"]):c["status"] for c in checks}
        if any(states.get((c["role"],c["code"]))!="通过" for c in changes):
            raise ValueError("选区修改未通过重读 / Focus changes did not survive reopening")
        got,bad = defaultdict(list),set()
        for c in checks:
            key = c["code"][6:]
            if c["status"]=="待复核":
                bad.add(key)
            else:
                got[c["role"]].append(key)
        measured = set().union(*got.values())
        missing = (required-measured) | (required & bad)
        for key in sorted(missing):
            checks.append(report.record("scope","coverage."+key,"focus","未实测",None,key,
                                        "必查属性缺少完整证据，请核对模板、角色和检查范围"))
        excluded = {k:sorted(v.keys()-rules.get(k,{}).keys()) for k,v in profile["focus"].items()}
        detail = dict(catalog=coverage.CATALOG,template_inventory="available",scope="focus",
                      template_rules={k:sorted(v) for k,v in profile["focus"].items()},
                      measured_by_role=dict(got),measured=sorted(measured),unverified=sorted(bad|missing),
                      required=sorted(required),missing_required=sorted(missing),conflicts=[],
                      excluded_by_role={k:v for k,v in excluded.items() if v},
                      excluded=sorted(set().union(*excluded.values())-measured-bad-missing),
                      target_detected=coverage.inventory(parts,root)["detected"],selected_native=[])
        storage.dump(folder/"scope.json",dict(plan,only=sorted(only),active=list(rules)))
        meta = {"任务":args.command,"原稿 SHA-256":digest,"复查文件 SHA-256":new_digest,
                "规则 SHA-256":rule_digest,"样式范围":"focus","校样":"未实测，仅核对文档结构"}
        if sha(args.source.read_bytes())!=digest:
            raise ValueError("原稿已变化 / Input changed")
        return report.write(folder,meta,checks,changes,coverage=detail)
