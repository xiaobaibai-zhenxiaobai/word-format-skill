"""A finite inventory of observable template settings and actual checks."""
from collections import defaultdict
from . import attributes as attr, layout
from .package import W, parse
from .roles import LOCKED
from .stylevalues import STYLE_KEYS
from .focus import KEYS as FOCUS_KEYS

SIGNALS = {"highlight":"highlight", "strike":"strike", "dstrike":"double_strike", "vanish":"hidden",
           "vertAlign":"vertical_position", "shd":"run_shading"}
DOCUMENT = {"doc_grid", "mirror_margins"}
DISCOVERY = set(SIGNALS.values()) | {"table_style"}
CATALOG = dict(writable=sorted(STYLE_KEYS - attr.CJK.keys()), page=sorted(layout.PAGE_KEYS), focus=sorted(FOCUS_KEYS),
               read_only=sorted(DOCUMENT | attr.CJK.keys()), discovery_only=sorted(DISCOVERY))


_STANDARD_PROPERTIES = {
    "Font": {
        "Bold":"bold", "Italic":"italic", "NameAscii":"font_latin",
        "NameFarEast":"font_east_asia", "NameOther":"font_high_ansi",
        "Scaling":"scale_pct", "Size":"size_pt", "Spacing":"char_spacing_pt",
        "TextColor":"color", "Underline":"underline",
    },
    "ParagraphFormat": {
        "Alignment":"align", "Borders":"paragraph_borders",
        "CharacterUnitFirstLineIndent":"first_line_chars",
        "CharacterUnitLeftIndent":"left_chars", "CharacterUnitRightIndent":"right_chars",
        "FirstLineIndent":"first_line_pt", "KeepTogether":"keep_lines", "KeepWithNext":"keep_next",
        "LeftIndent":"left_pt", "LineSpacing":"line_pt line_multiple", "LineSpacingRule":"line_rule",
        "LineUnitAfter":"after_lines", "LineUnitBefore":"before_lines",
        "PageBreakBefore":"page_break_before", "RightIndent":"right_pt",
        "Shading":"paragraph_shading", "SpaceAfter":"after_pt", "SpaceBefore":"before_pt",
        "TabStops":"tab_stops", "WidowControl":"widow_control",
    },
    "PageSetup": {
        "BottomMargin":"bottom_mm", "FooterDistance":"footer_mm", "Gutter":"gutter_mm",
        "HeaderDistance":"header_mm", "LeftMargin":"left_mm", "Orientation":"orientation",
        "PageHeight":"height_mm", "PageWidth":"width_mm", "RightMargin":"right_mm",
        "TopMargin":"top_mm",
    },
    "Cell": {"Borders":"cell_borders", "Shading":"cell_shading", "VerticalAlignment":"cell_vertical_align"},
}


def public_index():
    """Map familiar Word names to rule keys. Scopes have different permissions."""
    from .focus import WORD_PROPERTIES
    entries={}
    counts={scope:len(CATALOG[scope]) for scope in ("writable","page","focus")}
    for group,items in _STANDARD_PROPERTIES.items():
        for name,keys in items.items():
            scope="page" if group=="PageSetup" else "writable"
            entries[group+"."+name]=dict(scope=scope,keys=keys.split())
    for name,(key,*mode) in WORD_PROPERTIES.items():
        entry=dict(scope="focus",keys=[key])
        if mode:
            entry["mode"]=mode[0]
        entries[name]=entry
    return dict(parameter_counts=dict(counts,total=sum(counts.values())),
                word_properties=entries,focus_word_properties=WORD_PROPERTIES)


def required(raw):
    if raw is None:
        return set()
    requested = {s.strip() for s in raw.split(",")}
    if requested - set().union(*CATALOG.values()):
        raise ValueError("未知必查属性 / Unknown coverage key")
    return requested


def validate_inventory(info):
    def keys(items, allowed):
        return isinstance(items,list) and all(isinstance(k,str) and k in allowed for k in items)
    if (not isinstance(info,dict) or set(info)!={"settings","cells","detected","limited"}
            or not keys(info["cells"],attr.CELL) or not keys(info["detected"],DISCOVERY)
            or not isinstance(info["limited"],dict)
            or not all(keys(items,attr.TAGS) for items in info["limited"].values())):
        raise ValueError("模板属性清单无效")
    config = info["settings"]
    if (not isinstance(config,dict) or set(config)-DOCUMENT
            or type(config.get("mirror_margins")) not in (bool,type(None))
            or not isinstance(config.get("doc_grid",[]),list)):
        raise ValueError("文档设置无效")
    for grid in config.get("doc_grid",[]):
        if grid is not None and (not isinstance(grid,dict) or set(grid)-{"type","linePitch","charSpace"}
                or grid.get("type","default") not in ("default","lines","linesAndChars","snapToChars")
                or any(type(grid[k])!=int for k in grid.keys()-{"type"})):
            raise ValueError("文档网格无效")


def _settings(parts, root):
    settings = {}
    if "word/settings.xml" in parts:
        nodes = parse(parts["word/settings.xml"]).findall(W+"mirrorMargins")
        if nodes:
            settings["mirror_margins"] = attr.flag(nodes[0]) if len(nodes)==1 else None
    grids = []
    for section in layout.sections(root):
        nodes = section.findall(W+"docGrid")
        grid = {}
        if len(nodes)==1:
            for name in ("type","linePitch","charSpace"):
                value = nodes[0].get(W+name)
                if value is not None:
                    if name=="type" and value in ("default","lines","linesAndChars","snapToChars"):
                        grid[name] = value
                    elif name!="type" and value.lstrip("-").isdecimal() and len(value)<12 and "-" not in value[1:]:
                        grid[name] = int(value)
                    else:
                        grid = None
                        break
        elif nodes:
            grid = None
        grids.append(grid)
    if any(grid!={} for grid in grids):
        settings["doc_grid"] = grids
    return settings


def inventory(parts, root):
    # Also surface explicit cell properties when --cells was not supplied.
    signals = set()
    by_tag = {W+k:v for k,v in SIGNALS.items()}
    for n in root.iter(W+"rPr"):
        for child in n:
            if child.tag in by_tag:
                signals.add(by_tag[child.tag])
    if next(root.iter(W+"tblStyle"),None) is not None:
        signals.add("table_style")
    cells = {k for k,v in attr.CELL.items() if any(
        tc.find(W+v) is not None for tc in root.iter(W+"tcPr"))}
    return dict(settings=_settings(parts,root), detected=sorted(signals), cells=sorted(cells))


def extend_view(view, parts, root, styles, rows, explain):
    info = inventory(parts,root)
    limited = defaultdict(set)
    for entry, (_,p,role,_) in zip(view["paragraphs"],rows):
        if role in LOCKED:
            continue
        extra, blocked, origins = attr.observe(styles,p)
        entry["properties"].update(extra)
        if blocked:
            entry["limited"] = sorted(blocked)
            limited[role].update(blocked)
        if explain:
            evidence = styles.explain(p)
            evidence.update({k:[dict(value=v,source=origins[k])] for k,v in extra.items()})
            entry["evidence"] = evidence
    # Empty, nested or unselected cells cannot be inferred from adjacent text.
    chosen = {p.getparent() for _,p,_,_ in rows if p.getparent().tag==W+"tc"}
    for tc in root.iter(W+"tc"):
        if tc not in chosen:
            for k,v in attr.CELL.items():
                if tc.find(f"{W}tcPr/{W}{v}") is not None:
                    limited["unselected_cells"].add(k)
    info["limited"] = {r:sorted(keys) for r,keys in limited.items()}
    view["inventory"] = info
    view["catalog"] = CATALOG


def _setting_checks(expected, actual, match_sections):
    for key, goal in expected.items():
        have = actual.get(key)
        status = "未实测"
        if key=="mirror_margins":
            if have is not None and goal is not None:
                status = "通过" if have==goal else "不符合"
        elif key=="doc_grid":
            if have is not None:
                if len(have)!=len(goal) or (len(goal)>1 and not match_sections):
                    status = "待复核"
                elif all(goal) and all(have):
                    missing = any(set(g)-set(h) for g,h in zip(goal,have))
                    mismatch = any(g[k]!=h[k] for g,h in zip(goal,have) for k in g.keys() & h.keys())
                    status = "不符合" if mismatch else "未实测" if missing else "通过"
        if key=="mirror_margins":
            detail = ("稿件未明确设置镜像页边距，未推断开关状态，请在页面设置中确认"
                      if key not in actual else "只读核对镜像页边距，无法解析的值需人工确认")
        else:
            detail = "文档设置只读检查，多节网格需确认节顺序"
        yield dict(module="scope", code="document."+key, location="全文", status=status,
                   actual=have, expected=goal, detail=detail)


def summarize(profile, parts, root, opts, args, checks):
    """Use reopened results. No match, locked rows or sample conflicts cannot satisfy required keys."""
    rules,plan,only,selected,_ = opts
    must = required(getattr(args,"require_coverage",None))
    inventory_old = profile.get("inventory",{})
    current = inventory(parts,root)
    measured, uncertain, conflicts, excluded = set(), set(), set(), set()
    got = defaultdict(set)
    for row in checks:
        if row["code"]=="style.lock":
            uncertain.update(rules.get(row.get("role"),{}))
        elif row["code"].startswith("style.") and "role" in row:
            key = row["code"][6:]
            if row["status"] in ("通过","不符合"):
                measured.add(key)
                got[row["role"]].add(key)
            else:
                uncertain.add(key)
        if row["code"].startswith("conflict."):
            conflicts.add(row["code"][9:])
    excluded_by_role = {}
    for role,rule in profile["roles"].items():
        active = set(rules.get(role,{}))
        outside = rule.keys()-active
        if outside:
            excluded_by_role[role] = sorted(outside)
            excluded.update(outside)
        uncertain.update(active-got[role])
    for role,keys in inventory_old.get("limited",{}).items():
        for key in keys:
            if (selected and role not in selected) or (only and key not in only):
                excluded.add(key)
            elif key not in got[role]:
                uncertain.add(key)
    seen = set(inventory_old.get("detected",[]))
    # An explicit key whitelist never requests discovery-only properties.
    (excluded if only else uncertain).update(seen)
    for key in set(inventory_old.get("cells",[]))-measured:
        if (only and key not in only) or (selected and not any(key in r for r in rules.values())):
            excluded.add(key)
        else:
            uncertain.add(key)
    settings = inventory_old.get("settings",{})
    if only or selected:
        excluded.update(settings)
        for page in profile["pages"].values():
            excluded.update(page)
    else:
        for row in _setting_checks(settings,current["settings"],args.match_sections):
            key = row["code"][9:]
            (measured if row["status"] in ("通过","不符合") else uncertain).add(key)
            # A normal document often has a default pitch. Keep legacy check totals stable.
            if (row["status"]!="通过" or key in must or key=="mirror_margins"
                    or settings[key] != [{"linePitch":360}]):
                checks.append(row)
        for page in profile["pages"].values():
            (uncertain if any(x["code"]=="section-map" for x in checks) else measured).update(page)
    # Required keys never widen the role or cell selection.
    missing = (must-measured) | (must & (uncertain | conflicts))
    for key in sorted(missing):
        code = "coverage."+key
        checks.append(dict(module="scope", code=code, location="全文", status="未实测",
                           actual=None, expected=key, detail="必查属性缺少完整证据，请核对模板、角色和检查范围"))
    # Evidence and missing requirements take precedence over role exclusions.
    # Keep per-role exclusions so a measured key need not appear in both lists.
    excluded.difference_update(measured, uncertain, conflicts, missing)
    inventory_state = ("available" if inventory_old else
                       "unavailable" if args.profile and profile.get("source_sha256") else "not_applicable")
    return dict(catalog=CATALOG, document_expected=settings, document_observed=current["settings"],
                template_rules={r:sorted(v) for r,v in profile["roles"].items()},
                template_inventory=inventory_state, excluded_by_role=excluded_by_role,
                template_detected=sorted(seen | set(inventory_old.get("cells",[])) | set(settings)),
                target_detected=current["detected"], selected_native=sorted(plan),
                measured=sorted(measured), unverified=sorted(uncertain|missing),
                excluded=sorted(excluded), conflicts=sorted(conflicts),
                measured_by_role={k:sorted(v) for k,v in got.items() if v},
                limited_by_role=inventory_old.get("limited",{}),
                required=sorted(must), missing_required=sorted(missing))
