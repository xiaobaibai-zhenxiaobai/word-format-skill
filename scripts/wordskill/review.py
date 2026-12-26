"""Read-only layout annotations. No rendering, network, document text or link targets."""

from collections import Counter
import posixpath
from urllib.parse import unquote

from .package import R, W, parse

WP = "{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
VML = "{urn:schemas-microsoft-com:vml}"
EMU_TWIP = 635
EMU_MM = 36000


def _item(code, where, status, actual, expected, detail):
    return dict(module="review", code="review." + code, location=where, status=status,
                actual=actual, expected=expected, detail=detail)


def _integer(value):
    if isinstance(value, str) and len(value) <= 18:
        try:
            return int(value)
        except ValueError:
            pass
    return None


def _geometry(section):
    """Physical size and margins in EMU, retaining unknowns."""
    sizes = {}
    if section is not None:
        columns = section.find(W + "cols")
        if columns is not None:
            sizes["columns"] = max(len(columns.findall(W + "col")), _integer(columns.get(W + "num")) or 1)
        for tag, names in (("pgSz", ("w", "h")), ("pgMar", ("left", "right", "top", "bottom", "gutter"))):
            node = section.find(W + tag)
            if node is not None:
                for key in names:
                    raw = _integer(node.get(W + key))
                    if raw is not None:
                        sizes[key] = raw * EMU_TWIP
    return sizes


def _containers(root, rows):
    # sectPr describes the preceding section, including its terminal paragraph.
    geo, result = {}, {}
    numbers = {p: i for i, p, _, _ in rows}
    body = root.find(W + "body")
    if body is None:
        return result
    tables = sum(1 for _ in body.iterchildren(W + "tbl"))
    for node in reversed(body):
        if node.tag == W + "sectPr":
            geo = _geometry(node)
        elif node.tag == W + "p":
            section = node.find(f"{W}pPr/{W}sectPr")
            if section is not None:
                geo = _geometry(section)
            result[node] = (f"段落 {numbers[node]}" if node in numbers else "正文段落", geo)
        elif node.tag == W + "tbl":
            result[node] = (f"表格 {tables}", geo)
            tables -= 1
        else:
            result[node] = ("正文容器", geo)
    return result


def _axis(anchor, horizontal, size, geo):
    if anchor.get("simplePos") in ("1", "true", "on"):
        point = anchor.find(WP + "simplePos")
        return _integer(point.get("x" if horizontal else "y")) if point is not None else None
    pos = anchor.find(WP + ("positionH" if horizontal else "positionV"))
    if pos is None:
        return None
    start, end, dimension = ("left", "right", "w") if horizontal else ("top", "bottom", "h")
    frame = pos.get("relativeFrom")
    if frame == "page":
        origin, span = 0, geo.get(dimension)
    elif frame == "margin" and all(key in geo for key in (start, end, dimension)) and not geo.get("gutter"):
        origin = geo[start]
        span = geo[dimension] - geo[start] - geo[end]
    else:
        return None
    offset = _integer(pos.findtext(WP + "posOffset"))
    if offset is not None:
        return origin + offset
    alignment = pos.findtext(WP + "align")
    if span is None or size is None:
        return None
    delta = {start: 0, "center": (span - size) // 2, end: span - size}.get(alignment)
    return None if delta is None else origin + delta


def _mm(emu):
    return None if emu is None else round(emu / EMU_MM, 2)


def _drawing(node, where, geo, siblings, number):
    inline = node.tag == WP + "inline"
    extent = node.find(WP + "extent")
    width, height = [_integer(extent.get(k)) if extent is not None else None for k in ("cx", "cy")]
    actual = {"宽mm": _mm(width), "高mm": _mm(height)}
    code = "inline" if inline else "anchor"
    if not width or not height or width < 0 or height < 0:
        return _item(code, where, "待复核", actual, "尺寸为正", "缺少有效 wp:extent，请检查对象大小")
    if inline:
        limits = {}
        for label, keys in (("版心宽mm", ("w", "left", "right")), ("版心高mm", ("h", "top", "bottom"))):
            if all(k in geo for k in keys):
                limits[label] = geo[keys[0]] - geo[keys[1]] - geo[keys[2]]
        if "版心宽mm" in limits:
            limits["版心宽mm"] -= geo.get("gutter", 0)
        oversized = width > limits.get("版心宽mm", width) or height > limits.get("版心高mm", height)
        constrained = geo.get("columns", 1) > 1 or any(
            a.tag in (W + "tc", W + "txbxContent") for a in node.iterancestors())
        status = "待复核" if len(limits) != 2 or constrained or oversized else "通过"
        return _item(code, where, status, actual, {k: _mm(v) for k, v in limits.items()} or "版心尺寸",
                     ("对象大于名义版心" if oversized else
                      "需检查分栏或容器可用空间" if constrained else
                      "缺少纸张或页边距参数" if len(limits) != 2 else
                      "仅比较名义版心，缩进、分栏和分页需看渲染结果"))
    x = _axis(node, True, width, geo)
    y = _axis(node, False, height, geo)
    actual.update({"横坐标mm": _mm(x), "纵坐标mm": _mm(y)})
    notices = []
    for label, origin, size, limit in (("横向", x, width, geo.get("w")), ("纵向", y, height, geo.get("h"))):
        if ((origin is not None and origin < 0)
                or (limit is not None and (size > limit or origin is not None and origin + size > limit))):
            notices.append(label + "名义边界超出纸面")
        elif origin is None or limit is None:
            notices.append(label + "缺少绝对位置或纸张尺寸")
    if x is not None and y is not None:
        for other, left, top, right, bottom in siblings:
            if x < right and y < bottom and x + width > left and y + height > top:
                notices.append(f"与同段浮动对象 {other} 的投影相交")
                break
        # Bound work even for generated documents with thousands of shapes in one paragraph.
        if len(siblings) < 256:
            siblings.append((number, x, y, x + width, y + height))
        else:
            notices.append("同段可定位对象已超过 256 个，未做完整比对")
    if not notices:
        notices.append("名义尺寸在纸面内，请复核遮挡和绕排")
    return _item(code, where, "待复核", actual, "纸面内且无遮挡", "，".join(notices))


def _pictures(parts, root, locate):
    rels = "word/_rels/document.xml.rels"
    links = {e.get("Id"): e for e in parse(parts[rels])} if rels in parts else {}
    for n, img in enumerate(root.iter(A + "blip", VML + "imagedata"), 1):
        where = f"{locate(img)[0]} / 图片 {n}"
        embed = img.get(R + "embed") or img.get(R + "id")
        if img.get(R + "link"):
            yield _item("linked-image", where, "待复核", "链接图片", "可离线显示", "未读取外部资源")
        if not embed:
            if not img.get(R + "link"):
                yield _item("media", where, "待复核", "无嵌入标识", "图片关系", "请核对替代图或旧版图形")
            continue
        rel = links.get(embed)
        if rel is None or not rel.get("Type", "").endswith("/image"):
            yield _item("media", where, "不符合", "图片关系失效", "有效图片关系", "请在原文档重新嵌入")
            continue
        target = unquote(rel.get("Target", ""))
        if rel.get("TargetMode") == "External" or ":" in target or target.startswith("//"):
            yield _item("media", where, "待复核", "外部关系", "包内嵌图", "未读取外部资源")
            continue
        # Only look up a package key. Never resolve a filesystem path.
        key = posixpath.normpath(posixpath.join("/word", target)).lstrip("/")
        exists = bool(parts.get(key))
        yield _item("media", where, "通过" if exists else "不符合",
                    "存在" if exists else "缺失或为空", "非空图片部件", "仅验包内关系及部件，未解码图片")


def _links(root, locate):
    starts = list(root.iter(W + "bookmarkStart"))
    names = Counter(n.get(W + "name") for n in starts)
    ids = Counter(n.get(W + "id") for n in starts)
    ends = Counter(n.get(W + "id") for n in root.iter(W + "bookmarkEnd"))
    valid = {n.get(W + "name") for n in starts if n.get(W + "id") is not None
             and ids[n.get(W + "id")] == ends[n.get(W + "id")] == 1}
    good, total = 0, 0
    for node in root.iter(W + "hyperlink"):
        anchor = node.get(W + "anchor")
        if not anchor or node.get(R + "id"):
            continue
        total += 1
        if anchor in valid and names[anchor] == 1:
            good += 1
        else:
            status = "待复核" if anchor in ("_top", "_GoBack") or names[anchor] else "不符合"
            yield _item("bookmark", f"{locate(node)[0]} / 内链 {total}", status,
                        "书签不存在" if not names[anchor] else "书签重复或范围不完整",
                        "唯一且配对的书签", "请在 Word 中检查跳转目标")
    if total and good == total:
        yield _item("bookmark", "正文", "通过", good, total, "已核对内部超链接与书签配对，未实测跳转")


def _notes(parts, root):
    for kind, label in (("footnote", "脚注"), ("endnote", "尾注")):
        refs = Counter(n.get(W + "id") for n in root.iter(W + kind + "Reference"))
        path = f"word/{kind}s.xml"
        notes = Counter()
        if path in parts:
            notes.update(n.get(W + "id") for n in parse(parts[path]).findall(W + kind)
                         if n.get(W + "type", "normal") == "normal")
        if not (notes or refs):
            continue
        missing, extra = refs.keys() - notes.keys(), notes.keys() - refs.keys()
        status = "不符合" if missing or None in refs or any(c > 1 for c in notes.values()) else (
            "待复核" if extra or refs != notes else "通过")
        yield _item(kind, "正文及" + label, status, {"标记": sum(refs.values()), "注释": sum(notes.values()),
                    "缺失": len(missing), "未引用": len(extra)}, "标记与普通注释一一对应",
                    "按标识核对，排除分隔符和续页分隔符")


def review(parts, root, rows):
    """Return IDs, counts and geometry only. The passed document is never mutated."""
    from .styles import Styles
    from .delivery import image_risk
    from .toc import analyze
    styles = Styles(parts)
    context = _containers(root, rows)

    def locate(node):
        return next((context[a] for a in node.iterancestors() if a in context), ("正文", {}))

    records = []
    peers = {}
    counts = Counter()
    for node in root.iter(WP + "inline", WP + "anchor", W + "txbxContent"):
        if any(a.tag == MC + "Fallback" for a in node.iterancestors()):
            continue
        label = {WP + "inline": "嵌入对象", WP + "anchor": "浮动对象", W + "txbxContent": "文本框"}[node.tag]
        counts[label] += 1
        location, geo = locate(node)
        where = f"{location} / {label} {counts[label]}"
        if node.tag == W + "txbxContent":
            records.append(_item("textbox", where, "待复核", "独立文本框", "内容可见且无遮挡",
                                 "检查文本溢出和浮动位置，框内文字未参与正文验收"))
        else:
            p = next(node.iterancestors(W + "p"), node)
            result = _drawing(node, where, geo, peers.setdefault(p, []), counts[label])
            if node.tag==WP+"inline" and p.tag==W+"p" and (risk:=image_risk(p,styles)):
                result.update(status="不符合",detail="嵌入对象高于段落固定行距，可能被裁切。请改为最小值并检查校样。")
                result["actual"].update(risk)
            records.append(result)
    records.extend(analyze(root,rows,styles)[0])
    records.extend(_pictures(parts, root, locate))
    records.extend(_links(root, locate))
    records.extend(_notes(parts, root))
    return records
