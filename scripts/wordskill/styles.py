"""Resolve paragraph/run evidence and apply targeted edits to lxml w:p nodes."""

from collections import defaultdict
from . import attributes
import re

from lxml import etree as ET

from .stylevalues import (
    A, FONTS, PARA_FLAGS, RUN_FLAGS, RUN_KEYS, RUN_UNITS, STYLE_KEYS, UNITS, W,
    _valid, validate_rule, write_para, write_run,
)

__all__ = ["Styles", "STYLE_KEYS", "validate_rule"]


def _read(parts, name):
    if name not in parts:
        return ET.Element("missing")
    parser = ET.XMLParser(resolve_entities=False, load_dtd=False, no_network=True)
    root = ET.fromstring(parts[name], parser)
    if root.getroottree().docinfo.doctype:
        raise ValueError("样式与主题文件不应包含 DTD")
    return root


def _at(node, name, attr="val"):
    child = node.find(W + name) if node is not None else None
    return child.get(W + attr) if child is not None else None


def _bool(raw):
    if raw in ("true", "on", "1", None):
        return True
    if raw in ("false", "off", "0"):
        return False
    return None


def _number(raw, scale=1):
    try:
        return int(raw) / scale if scale != 1 else int(raw)
    except (TypeError, ValueError, OverflowError):
        return None


def _set(trace, key, value, source):
    if _valid(key, value):
        trace[key] = (value, source)
    else:
        trace.pop(key, None)


def _flags(node, flags, trace, source, toggles=False):
    for key, tag in flags.items():
        elt = node.find(W + tag)
        if elt is None:
            continue
        value = _bool(elt.get(W + "val"))
        if toggles and key in trace:
            if value is False:
                continue
            if value is True:
                value = not trace[key][0]
        _set(trace, key, value, source)


def _paragraph(node, trace, source):
    if node is None:
        return
    _flags(node, PARA_FLAGS, trace, source)
    if node.find(W + "jc") is not None:
        _set(trace, "align", _at(node, "jc"), source)
    spacing = node.find(W + "spacing")
    if spacing is not None:
        for base in ("before", "after"):
            auto = spacing.get(W + base + "Autospacing")
            lines, points = spacing.get(W + base + "Lines"), spacing.get(W + base)
            if lines is None and points is None and auto is None:
                continue
            if auto is not None:
                trace["_" + base + "_auto"] = (_bool(auto), source)
            if lines is not None or points is not None:
                trace.pop(base + "_lines", None)
                trace.pop(base + "_pt", None)
                key = base + ("_lines" if lines is not None else "_pt")
                _set(trace, key, _number(lines if lines is not None else points, UNITS[key]), source)
        if W + "lineRule" in spacing.attrib:
            _set(trace, "line_rule", spacing.get(W + "lineRule"), source)
        if W + "line" in spacing.attrib:
            trace["_line"] = (spacing.get(W + "line"), source)
    ind = node.find(W + "ind")
    if ind is not None:
        for side, attrs in (("left", ("start", "left")), ("right", ("end", "right")),
                            ("first_line", ("hanging", "firstLine"))):
            found = next(((attr, suffix) for suffix in ("Chars", "") for attr in attrs
                          if W + attr + suffix in ind.attrib), None)
            if not found:
                continue
            attr, suffix = found
            key = side + ("_chars" if suffix else "_pt")
            trace.pop(side + "_chars", None)
            trace.pop(side + "_pt", None)
            sign = -1 if attr == "hanging" else 1
            _set(trace, key, _number(ind.get(W + attr + suffix), sign * UNITS[key]), source)


def _finish_para(trace):
    for side in ("before", "after"):
        if trace.pop("_" + side + "_auto", (False,))[0] is not False:
            trace.pop(side + "_pt", None)
            trace.pop(side + "_lines", None)
    if "_line" in trace:
        raw, source = trace.pop("_line")
        # A line value without a lineRule uses WordprocessingML's automatic unit.
        mode = trace.setdefault("line_rule", ("auto", "line (default unit)"))[0]
        key = "line_multiple" if mode == "auto" else "line_pt"
        _set(trace, key, _number(raw, UNITS[key]), source)
    return trace


def _font_map(parts):
    path = "word/theme/theme1.xml"
    if path not in parts:
        themes = [name for name in parts if re.fullmatch(r"word/theme/theme\d+\.xml", name)]
        if len(themes) != 1:
            return {}
        path = themes[0]
    theme = _read(parts, path)
    language = _at(_read(parts, "word/settings.xml"), "themeFontLang", "eastAsia")
    script = {"zh-CN": "Hans", "zh-SG": "Hans", "zh-TW": "Hant", "zh-HK": "Hant",
              "zh-MO": "Hant", "ja-JP": "Jpan", "ko-KR": "Hang"}.get(language)
    fonts = {}
    for kind in ("major", "minor"):
        scheme = theme.find(f".//{A}fontScheme/{A}{kind}Font")
        if scheme is None:
            continue
        for tag, slots in (("latin", ("Ascii", "HAnsi")), ("ea", ("EastAsia",))):
            entry = scheme.find(A + tag)
            name = entry.get("typeface") if entry is not None else None
            if tag == "ea" and not name and script:
                name = next((e.get("typeface") for e in scheme.findall(A + "font")
                             if e.get("script") == script), None)
            if name:
                for slot in slots:
                    fonts[kind + slot] = name
    return fonts


def _run(node, trace, source, themes, toggles=False):
    if node is None:
        return
    _flags(node, RUN_FLAGS, trace, source, toggles)
    fonts = node.find(W + "rFonts")
    if fonts is not None:
        for key, field in FONTS.items():
            theme = fonts.get(W + field + "Theme")
            if theme:
                trace["_theme_"+key] = (theme,source)
                _set(trace, key, themes.get(theme), source + " → theme." + theme)
            elif W + field in fonts.attrib:
                trace.pop("_theme_"+key,None)
                _set(trace, key, fonts.get(W + field), source)
    for key, (tag, scale) in RUN_UNITS.items():
        if node.find(W + tag) is not None:
            _set(trace, key, _number(_at(node, tag), scale), source)
    if node.find(W + "u") is not None:
        _set(trace, "underline", _at(node, "u"), source)
    color = node.find(W + "color")
    if color is not None:
        # A cached fallback RGB is not evidence of the current theme color.
        if color.get(W+"themeColor"):
            trace["_theme_color"] = (tuple(color.get(W+k) for k in ("themeColor","themeTint","themeShade")),source)
        else:
            trace.pop("_theme_color",None)
        value = None if color.get(W + "themeColor") else color.get(W + "val")
        _set(trace, "color", value.upper() if value and value != "auto" else value, source)
    for tag in ("vertAlign", "vanish", "position", "rtl", "cs", "specVanish", "webHidden"):
        elt = node.find(W + tag)
        if elt is not None:
            value = elt.get(W + "val")
            if tag not in ("vertAlign", "position"):
                value = _bool(value)
            trace["_" + tag] = (value, source)


def _safe_run(trace):
    return (trace.get("_vertAlign", ("baseline",))[0] == "baseline"
            and trace.get("_position", ("0",))[0] == "0"
            and all(trace.get("_" + key, (False,))[0] is False
                    for key in ("vanish", "specVanish", "webHidden", "rtl", "cs")))


def _runs_in_fields(root):
    inside = set()
    depth = 0
    for run in root.iter(W + "r"):
        if depth:
            inside.add(run)
        for mark in run.findall(W + "fldChar"):
            if mark.get(W + "fldCharType") == "begin":
                depth += 1
            elif mark.get(W + "fldCharType") == "end":
                depth = max(depth - 1, 0)
    return inside


def _values(trace):
    return {key: value for key, (value, _) in trace.items() if key in STYLE_KEYS}


def _same(values, expected):
    return all(v == expected for v in values)


def resolve_numbering(properties):
    """Closest explicit level wins. A zero numId cancels inherited numbering."""
    level = None
    for pp in properties:
        num = pp.find(W+"numPr") if pp is not None else None
        if num is None:
            continue
        if level is None:
            level = _at(num,"ilvl")
        nid = _at(num,"numId")
        if nid:
            return None if nid == "0" else (nid, level or "0")
    return None


class Styles:
    """A per-package resolver. Use a fresh instance after changing field structure."""

    def __init__(self, parts):
        styles = _read(parts, "word/styles.xml")
        self._themes = _font_map(parts)
        self._fields = {}
        self._styles = {}
        self._defaults = {}
        for style in styles.findall(W + "style"):
            kind, key = style.get(W + "type", "paragraph"), style.get(W + "styleId")
            if not key:
                continue
            self._styles[kind, key] = style
            if _bool(style.get(W + "default", "0")):
                self._defaults[kind] = key
        self._p = {}
        self._r = {}
        defaults = styles.find(W + "docDefaults")
        self.default_pp = styles.find(f"{W}docDefaults/{W}pPrDefault/{W}pPr")
        self.default_rp = styles.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
        if defaults is not None:
            _paragraph(defaults.find(f"{W}pPrDefault/{W}pPr"), self._p, "docDefaults")
            _run(defaults.find(f"{W}rPrDefault/{W}rPr"), self._r, "docDefaults", self._themes)
        self._cache = {}
        self._incomplete = set()

    def _chain(self, kind, key):
        key = key or self._defaults.get(kind)
        pair = (kind, key)
        if pair not in self._cache:
            seen = set()
            chain = []
            while key:
                item = self._styles.get((kind, key))
                if key in seen or item is None:
                    self._incomplete.add(pair)
                    break
                seen.add(key)
                chain.append((key, item))
                key = _at(item, "basedOn")
            self._cache[pair] = chain
        return self._cache[pair]

    def _paragraph_styles(self, p):
        return self._chain("paragraph", _at(p.find(W + "pPr"), "pStyle"))

    def incomplete(self, p):
        """Flag only references used here, including cycles and missing bases."""
        def unresolved(kind, key):
            self._chain(kind, key)
            return (kind, key or self._defaults.get(kind)) in self._incomplete
        if unresolved("paragraph", _at(p.find(W+"pPr"), "pStyle")):
            return True
        return any(unresolved("character",_at(r.find(W+"rPr"), "rStyle"))
                   for r in p.findall(W+"r"))

    def paragraph_properties(self, p):
        yield p.find(W+"pPr")
        for _, style in self._paragraph_styles(p):
            yield style.find(W+"pPr")

    def list_info(self, p):
        return resolve_numbering(self.paragraph_properties(p))

    def outline(self, p):
        return next((v for pp in self.paragraph_properties(p)
                     if (v := _at(pp,"outlineLvl")) is not None), None)

    def name(self, p):
        chain = self._paragraph_styles(p)
        if chain:
            key, style = chain[0]
            return _at(style, "name") or key
        return _at(p.find(W + "pPr"), "pStyle") or ""

    def level(self, p):
        chain = self._paragraph_styles(p)
        raw = self.outline(p)
        if raw is not None:
            index = _number(raw)
            return index + 1 if index is not None and 0 <= index < 9 else None
        for name in [self.name(p)] + [v for k, s in chain for v in (k, _at(s, "name"))]:
            match = re.fullmatch(r"(?:heading|标题)\s*([1-9])", (name or "").strip(), re.I)
            if match:
                return int(match.group(1))
        return None

    def _trace(self, p):
        pp, base = self._p.copy(), self._r.copy()
        for key, style in reversed(self._paragraph_styles(p)):
            _paragraph(style.find(W + "pPr"), pp, "paragraph." + key)
            _run(style.find(W + "rPr"), base, "paragraph." + key, self._themes, True)
        _paragraph(p.find(W + "pPr"), pp, "pPr")
        root = p.getroottree().getroot()
        if root not in self._fields:
            self._fields[root] = _runs_in_fields(root)
        runs = []
        for run in p.findall(W + "r"):
            if run in self._fields[root] or any(
                child.tag not in (W + "rPr", W + "t", W + "lastRenderedPageBreak", W + "tab")
                for child in run
            ):
                continue
            if not any((t.text or "").strip() for t in run.findall(W + "t")):
                continue
            rp = run.find(W + "rPr")
            if rp is not None and rp.find(W + "rPrChange") is not None:
                continue
            key = _at(rp, "rStyle")
            trace = base.copy()
            for name, style in reversed(self._chain("character", key)):
                _run(style.find(W + "rPr"), trace, "character." + name, self._themes, True)
            _run(rp, trace, "rPr", self._themes)
            if _safe_run(trace):
                runs.append((run, trace, bool(key)))
        return _finish_para(pp), runs

    def explain(self, p):
        """Distinct evidence for each property, without copying document text."""
        if self.incomplete(p):
            return {}
        para, runs = self._trace(p)
        observations = defaultdict(list)
        for trace in [para] + [trace for _, trace, _ in runs]:
            for key, (value, source) in trace.items():
                if key in STYLE_KEYS:
                    item = {"value": value, "source": source}
                    if item not in observations[key]:
                        observations[key].append(item)
        return dict(observations)

    def mixed_layout(self, p):
        """Detect large size differences without treating emphasis as a code block."""
        if len(p.findall(W+"r"))<2:
            return False
        _,runs=self._trace(p)
        sizes=[trace["size_pt"][0] for _,trace,_ in runs if "size_pt" in trace]
        if len(sizes)<len(runs) and sizes and max(sizes)>=18:
            return True
        return bool(sizes and max(sizes)>=1.5*min(sizes) and max(sizes)-min(sizes)>=4)

    def sample(self, p):
        """Learn only uniform ordinary text. No inferred defaults from the host."""
        if self.incomplete(p):
            return {}
        para, runs = self._trace(p)
        result = _values(para)
        group = [_values(t) for _, t, styled in runs if not styled] or [_values(t) for _, t, _ in runs]
        if group:
            for key, value in group[0].items():
                if all(record.get(key) == value for record in group):
                    result[key] = value
        if result.get("font_high_ansi") == result.get("font_latin"):
            result.pop("font_high_ansi", None)
        return result

    def check(self, p, rule, apply=False, *, exact_keys=False):
        """Return one result per requested property and verify each changed value."""
        validate_rule(rule)
        if self.incomplete(p):
            return [dict(code="style."+k,status="待复核",actual=None,expected=v,
                         detail="样式继承链缺失或循环，保留原段落") for k,v in rule.items()]
        extra = attributes.check(self, p, {k:v for k,v in rule.items() if k in attributes.TAGS}, apply)
        rule = {k:v for k,v in rule.items() if k not in attributes.TAGS}
        if not rule:
            return extra
        para, runs = self._trace(p)
        base = _values(para)
        ordinary = [item for item in runs if not item[2]]
        group = ordinary or runs
        uniform_ansi = (len({trace.get("font_high_ansi",(None,))[0] for _,trace,_ in ordinary}) <= 1
                        and not any("_theme_font_high_ansi" in trace and "font_high_ansi" not in trace
                                    for _,trace,_ in ordinary))
        changed, rows = set(), extra
        for key, goal in rule.items():
            if key == "color" and goal != "auto":
                goal = goal.upper()
            is_run = key in RUN_KEYS
            values = ([trace.get(key, (None,))[0] for _, trace, _ in group]
                      if is_run else [base.get(key)])
            unique = list(dict.fromkeys(values))
            actual = unique[0] if len(unique) == 1 else unique
            themes = {trace.get("_theme_"+key,(None,))[0] for _,trace,_ in group} if is_run else set()
            repairable = False
            detail = ""
            if not values:
                status, detail = "未适用", "没有可检查的普通文字"
            elif _same(values, goal):
                status = "通过"
            elif is_run and not ordinary:
                status, detail = "待复核", "字符样式已保留"
            elif is_run and (len(unique) > 1 or len(themes)>1):
                status, detail = "待复核", "段内存在不同取值，保留局部强调"
            elif (exact_keys and key in ("line_pt", "line_multiple") and "line_rule" not in rule
                  and base.get("line_rule") not in (("auto",) if key == "line_multiple" else ("exact", "atLeast"))):
                status, detail = "待复核", "当前行距模式不兼容或未知，切换时请同时选择 line_rule 和行距值"
            elif (key == "line_rule" and not ({"line_pt", "line_multiple"} & rule.keys())
                  and ("line_pt" in base or "line_multiple" in base)
                  and (goal == "auto") != (base.get("line_rule") == "auto")):
                status, detail = "待复核", "转换行距单位需要给出对应行距值"
            elif not apply:
                repairable = True
                status, detail = "待复核", "未明确设置" if actual is None else "与规则不符"
            else:
                if is_run:
                    for run, trace, _ in ordinary:
                        if trace.get(key, (None,))[0] != goal:
                            sync = (not exact_keys and uniform_ansi and "font_high_ansi" not in rule and
                                    trace.get("font_high_ansi", (None,))[0] in
                                    (None, trace.get("font_latin", (None,))[0]))
                            write_run(run, key, goal, sync)
                else:
                    write_para(p, key, goal, rule, base, exact_keys=exact_keys)
                changed.add(key)
                status, detail = "待复核", "写入后未能确认"
            if is_run and ordinary and len(ordinary) != len(runs):
                detail = (detail + " " if detail else "") + "独立字符样式不参与普通文字验收"
            rows.append(dict(code="style." + key, status=status, actual=actual, expected=goal, detail=detail))
            if repairable:
                rows[-1]["repairable"] = True
        if changed:
            para, runs = self._trace(p)
            for row in rows:
                key = row["code"].split(".")[1]
                if key not in changed:
                    continue
                values = ([trace.get(key, (None,))[0] for _, trace, styled in runs if not styled]
                          if key in RUN_KEYS else [_values(para).get(key)])
                if values and _same(values, row["expected"]):
                    row["status"] = "已修复"
                    row["detail"] = "写入后复查一致" + (
                        "，保留独立字符样式" if key in RUN_KEYS and len(values) < len(runs) else "")
        return rows
