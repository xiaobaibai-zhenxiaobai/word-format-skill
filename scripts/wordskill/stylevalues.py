"""WordprocessingML property names, representable units and direct formatting."""

from math import isfinite
import re

from lxml import etree as ET
from . import attributes

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"

RUN_FLAGS = {"bold": "b", "italic": "i"}
PARA_FLAGS = {"keep_next": "keepNext", "keep_lines": "keepLines",
              "widow_control": "widowControl", "page_break_before": "pageBreakBefore"}
FONTS = {"font_east_asia": "eastAsia", "font_latin": "ascii", "font_high_ansi": "hAnsi"}
RUN_UNITS = {"size_pt": ("sz", 2), "char_spacing_pt": ("spacing", 20), "scale_pct": ("w", 1)}
RUN_KEYS = frozenset({*RUN_FLAGS, *FONTS, *RUN_UNITS, "underline", "color"})
UNITS = {"before_pt": 20, "after_pt": 20, "before_lines": 100, "after_lines": 100,
         "line_pt": 20, "line_multiple": 240, "left_pt": 20, "right_pt": 20,
         "first_line_pt": 20, "left_chars": 100, "right_chars": 100, "first_line_chars": 100}
ENUMS = {
    "line_rule": {"auto", "atLeast", "exact"},
    "underline": set("none single words double thick dotted dottedHeavy dash dashedHeavy "
                     "dashLong dashLongHeavy dotDash dashDotHeavy dotDotDash dashDotDotHeavy "
                     "wave wavyHeavy wavyDouble".split()),
    "align": set("left center right both distribute start end numTab "
                 "mediumKashida highKashida lowKashida thaiDistribute".split()),
}
STYLE_KEYS = frozenset({*RUN_KEYS, *PARA_FLAGS, *UNITS, *ENUMS, *attributes.TAGS})
# Schema order also keeps new direct properties before tracked changes and sectPr.
R_ORDER = ("rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss "
           "imprint noProof snapToGrid vanish webHidden color spacing w kern position sz szCs "
           "highlight u effect bdr shd fitText vertAlign rtl cs em lang eastAsianLayout "
           "specVanish oMath rPrChange")
P_ORDER = ("pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers "
           "pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE "
           "autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents "
           "suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle "
           "rPr sectPr pPrChange")
ORDER = {W + key: {W + tag: i for i, tag in enumerate(order.split())}
         for key, order in (("pPr", P_ORDER), ("rPr", R_ORDER))}


def _valid(key, value):
    if key in attributes.TAGS:
        return attributes.valid(key, value)
    if key in RUN_FLAGS or key in PARA_FLAGS:
        return type(value) is bool
    if key in FONTS:
        return (isinstance(value, str) and 0 < len(value) <= 128 and value.strip()
                and all(ch.isprintable() or ch == "\u3000" for ch in value))
    if key == "color":
        return isinstance(value, str) and (value == "auto" or re.fullmatch("[a-fA-F0-9]{6}", value))
    if key in ENUMS:
        return isinstance(value, str) and value in ENUMS[key]
    if key not in UNITS and key not in RUN_UNITS:
        return False
    if type(value) not in (int, float) or abs(value) > 100000 or not isfinite(value):
        return False
    if key in ("size_pt", "line_pt", "line_multiple") and value <= 0:
        return False
    if key == "scale_pct" and not 1 <= value <= 600:
        return False
    if key.startswith(("before_", "after_")) and value < 0:
        return False
    scaled = value * (UNITS[key] if key in UNITS else RUN_UNITS[key][1])
    return abs(scaled - round(scaled)) < 1e-7


def validate_rule(rule):
    """Throw before any mutation. Do not silently round unrepresentable values."""
    if not isinstance(rule, dict):
        raise ValueError("样式规则需要 JSON 对象")
    for key, value in rule.items():
        if not _valid(key, value):
            raise ValueError(f"无效的样式键或取值 {key!r} = {value!r}")
    for group in ("left", "right", "before", "after", "first_line", "line"):
        if group + "_pt" in rule and group + ("_multiple" if group == "line" else
                                              "_lines" if group in ("before", "after") else "_chars") in rule:
            raise ValueError(f"不能为 {group} 同时指定两种单位")
    if ("line_pt" in rule and rule.get("line_rule") == "auto"
            or "line_multiple" in rule and rule.get("line_rule", "auto") != "auto"):
        raise ValueError("行距模式与单位不一致")


def _ensure(node, name):
    found = node.find(W + name)
    if found is not None:
        return found
    prop = ET.Element(W + name)
    order = ORDER.get(node.tag)
    index = 0
    if order:
        index = next((i for i, child in enumerate(node)
                      if order.get(child.tag, len(order)) > order[prop.tag]), len(node))
    node.insert(index, prop)
    return prop


def _unset(prop, *keys):
    for key in keys:
        prop.attrib.pop(W + key, None)


def write_run(run, key, value, sync_latin=True):
    rp = _ensure(run, "rPr")
    if key in FONTS:
        fonts = _ensure(rp, "rFonts")
        for name in (["ascii", "hAnsi"] if key == "font_latin" and sync_latin else [FONTS[key]]):
            _unset(fonts, name + "Theme")
            fonts.set(W + name, value)
        return
    if key in RUN_FLAGS:
        prop = _ensure(rp, RUN_FLAGS[key])
        val = "1" if value else "0"
    elif key in RUN_UNITS:
        name, unit = RUN_UNITS[key]
        prop = _ensure(rp, name)
        val = str(round(value * unit))
    elif key == "color":
        prop = _ensure(rp, "color")
        _unset(prop, "themeColor", "themeTint", "themeShade")
        val = value
    elif key == "underline":
        prop, val = _ensure(rp, "u"), value
    else:
        raise ValueError(key)
    prop.set(W + "val", val)


def write_para(p, key, value, rule, current, *, exact_keys=False):
    pp = _ensure(p, "pPr")
    if key in PARA_FLAGS:
        _ensure(pp, PARA_FLAGS[key]).set(W + "val", "1" if value else "0")
    elif key == "align":
        _ensure(pp, "jc").set(W + "val", value)
    elif key.startswith(("before_", "after_", "line_")):
        prop = _ensure(pp, "spacing")
        if key == "line_rule":
            prop.set(W + "lineRule", value)
        elif key.startswith("line_"):
            mode = "auto" if key == "line_multiple" else "exact"
            if key == "line_pt" and current.get("line_rule") == "atLeast":
                mode = "atLeast"
            if not exact_keys or "line_rule" in rule:
                prop.set(W + "lineRule", rule.get("line_rule", mode))
            prop.set(W + "line", str(round(value * UNITS[key])))
        else:
            side, unit = key.split("_")
            _unset(prop, side, side + "Lines")
            prop.set(W + side + "Autospacing", "0")
            prop.set(W + side + ("Lines" if unit == "lines" else ""), str(round(value * UNITS[key])))
    elif key in UNITS:
        prop = _ensure(pp, "ind")
        side, unit = key.rsplit("_", 1)
        if side == "first_line":
            attrs = ("firstLine", "hanging")
            name = attrs[int(value < 0)]
            value = abs(value)
        else:
            attrs = (side, "start" if side == "left" else "end")
            name = side
        for attr in attrs:
            _unset(prop, attr, attr + "Chars")
        prop.set(W + name + ("Chars" if unit == "chars" else ""), str(round(value * UNITS[key])))
    else:
        raise ValueError(key)
