"""Local proof checks. Desktop rendering requires an explicit trusted request.
No manuscript strings from the PDF are included in findings.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import math
import os
from contextlib import closing, contextmanager
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from .conventions import cover_label, FIG_LABEL, IDENTITY, TABLE_LABEL


def _record(module, code, location, status, actual, expected, detail="", **meta):
    return dict(module=module, code=code, location=location, status=status,
                actual=str(actual), expected=str(expected), detail=detail, **meta)


def _digest(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as fd:
        for block in iter(lambda: fd.read(1 << 20), b""):
            checksum.update(block)
    return checksum.hexdigest()


def _libraries():
    try:
        import pypdfium2 as pdf
        import numpy as np
        import PIL.Image  # noqa: F401
    except ImportError as exc:
        raise RuntimeError("PDF 校样检查需要 pypdfium2、Pillow 和 numpy。") from exc
    return pdf, np


@contextmanager
def _pdf(path):
    pdf, _ = _libraries()
    path = Path(path)
    if path.stat().st_size > 256 * 1024**2:
        raise ValueError("PDF 超过 256 MiB，请按页拆分后再检查。")
    try:
        with pdf.PdfDocument(str(path)) as doc:
            if not 1 <= len(doc) <= 2000:
                raise ValueError("单份校样应含 1 至 2000 页。")
            yield doc
    except pdf.PdfiumError as exc:
        raise ValueError("校样无法打开或读取，请检查文件完整性及加密状态。") from exc


def _raster(page):
    """Return RGB ink including vector paths, so vector-only pages are not called empty."""
    _, np = _libraries()
    w, h = page.get_size()
    if not all(math.isfinite(a) and 1 <= a <= 14400 for a in (w, h)):
        raise ValueError("PDF 页面尺寸异常，请核实后重试。")
    scale = min(1.0, 1600 / max(w, h))
    with closing(page.render(scale=scale, rev_byteorder=True, limit_image_cache=True)) as bitmap:
        return np.array(bitmap.to_pil().convert("RGB"), dtype=np.uint8, copy=True)


def _font_key(name):
    # Compare PDF BaseFont names, not PDFium's local fallback family name.
    return "".join(re.sub(r"^[A-Z]{6}\+", "", name).split()).casefold()


def _clip_fraction(obj, api, box):
    """Bounding-box upper bound on visibility. Do not infer intent from a crop."""
    clip=api.FPDFPageObj_GetClipPath(obj.raw)
    if not clip:
        return None
    x0,y0,x1,y1=box
    left,bottom,right,top=box
    count=api.FPDFClipPath_CountPaths(clip)
    if not 0<count<=32:
        return None
    for index in range(count):
        n=api.FPDFClipPath_CountPathSegments(clip,index)
        if not 3<=n<=256:
            return None
        points=[]
        for j in range(n):
            seg=api.FPDFClipPath_GetPathSegment(clip,index,j)
            x,y=ctypes.c_float(),ctypes.c_float()
            if not seg or not api.FPDFPathSegment_GetPoint(seg,ctypes.byref(x),ctypes.byref(y)):
                return None
            if not math.isfinite(x.value) or not math.isfinite(y.value):
                return None
            points.append((x.value,y.value))
        xs,ys=zip(*points)
        if max(xs)<=min(xs) or max(ys)<=min(ys):
            return None
        left,bottom=max(left,min(xs)),max(bottom,min(ys))
        right,top=min(right,max(xs)),min(top,max(ys))
    return round(100*max(0,min((right-left)/(x1-x0),(top-bottom)/(y1-y0))),1)


def _toc_columns(groups,width):
    # Use end glyphs, not the first digit of multi-digit folios.
    ends=[]
    for _,row in groups:
        ordered=sorted(row)
        line="".join(c for _,c,_ in ordered)
        if (re.search(r"[.．·…․]{4,}(?:[0-9]{1,5}|[ivxlcdm]{1,8})$",line,re.I)
                and ordered[-1][0]>.55*width):
            ends.append(ordered[-1][0])
    if len(ends)>=3 and max(ends)-min(ends)>max(7,.012*width):
        return dict(entries=len(ends),spread_pt=round(max(ends)-min(ends),1))
    return None


def _object_risks(page, shape, *, compare, collect_fonts, clips=None):
    """Inspect direct objects in paint order. Bounds are clues, not proof of clipping."""
    pdf,np = _libraries()
    api = pdf.raw
    left,bottom,right,top = page.get_bbox()
    height,width = shape
    sx,sy = width/max(1,right-left),height/max(1,top-bottom)
    horizontal,vertical = set(),set()
    seen = None
    images = outside = unreadable = 0
    fonts = set()
    overlap = False
    for obj in page.get_objects(max_depth=1):
        kind = obj.type
        if kind == api.FPDF_PAGEOBJ_TEXT:
            if compare or collect_fonts:
                try:
                    font = obj.get_font()
                    name = font.get_base_name()
                    if compare and not name:
                        name = font.get_family_name()
                    if name:
                        fonts.add(_font_key(name))
                    else:
                        unreadable += 1
                except (AttributeError,ValueError,pdf.PdfiumError):
                    unreadable += 1
            if compare or overlap or api.FPDFTextObj_GetTextRenderMode(obj) in (3,7):
                continue
        elif kind != api.FPDF_PAGEOBJ_IMAGE and (compare or kind != api.FPDF_PAGEOBJ_PATH):
            continue
        try:
            l,b,r,t = obj.get_bounds()
        except (ValueError,pdf.PdfiumError):
            unreadable += 1
            continue
        if not all(math.isfinite(v) for v in (l,b,r,t)):
            unreadable += 1
            continue
        w,h = r-l,t-b
        if kind == api.FPDF_PAGEOBJ_TEXT:
            if w>=3 and h>=4 and left<(l+r)/2<right and bottom<(b+t)/2<top:
                if seen is None:
                    seen = np.zeros(shape,dtype=bool)
                x,y = int(((l+r)/2-left)*sx),int((top-(b+t)/2)*sy)
                seen[min(y,height-1),min(x,width-1)] = True
            continue
        if kind == api.FPDF_PAGEOBJ_IMAGE:
            images += int(w>24 and h>20)
            if clips is not None and w>=36 and h>=36 and not compare:
                fraction=_clip_fraction(obj,api,(l,b,r,t))
                if fraction is not None and fraction<80:
                    clips.append(fraction)
            outside += int(l<left-1 or b<bottom-1 or r>right+1 or t>top+1)
        else:
            # Parallel rules that cross a crop edge at distinct positions.
            if (w>=36 and 0<=h<=3 and bottom<b<top and
                    (l<left-1<r or l<right+1<r)):
                horizontal.add(round((b+t)/2))
            if (h>=36 and 0<=w<=3 and left<l<right and
                    (b<bottom-1<t or b<top+1<t)):
                vertical.add(round((l+r)/2))
            if w<18 or h<10 or seen is None or overlap or api.FPDFPath_CountSegments(obj)!=5:
                continue
            fill,stroke = ctypes.c_int(),ctypes.c_int()
            rgba = [ctypes.c_uint() for _ in range(4)]
            if (not api.FPDFPath_GetDrawMode(obj,ctypes.byref(fill),ctypes.byref(stroke))
                    or fill.value==api.FPDF_FILLMODE_NONE
                    or not api.FPDFPageObj_GetFillColor(obj,*(ctypes.byref(c) for c in rgba))
                    or rgba[-1].value!=255):
                continue
        if seen is not None and not overlap and w>=18 and h>=10:
            # Exclude touches along an object's edge. An image painted before
            # text cannot obscure it. Ignore out-of-page and empty slices.
            x0,x1 = max(0,int((l+1-left)*sx)),min(width,int((r-1-left)*sx))
            y0,y1 = max(0,int((top-t+1)*sy)),min(height,int((top-b-1)*sy))
            if x1>x0 and y1>y0 and seen[y0:y1,x0:x1].any():
                overlap = True
    return images,outside,unreadable,fonts,overlap,max(len(horizontal),len(vertical))>=2


def _sample_glyph(raster,box,bounds,value,buckets,np):
    # A missing CJK font can give perfectly extractable Unicode for identical
    # .notdef squares. Keep only a per-page monochrome signature in memory.
    left,bottom,right,top = bounds
    l,b,r,t = box
    h,w = raster.shape[:2]
    if not (right>left and top>bottom and left<=l<r<=right and bottom<=b<t<=top):
        return
    x,x2 = (round((u-left)*w/(right-left)) for u in (l,r))
    y,y2 = (round((top-u)*h/(top-bottom)) for u in (t,b))
    if not (4<=x2-x<=96 and 4<=y2-y<=96):
        return
    tile = raster[y:y2,x:x2].mean(axis=2)<190
    yy,xx = np.nonzero(tile)
    if len(xx)<4:
        return
    tile = tile[yy.min():yy.max()+1,xx.min():xx.max()+1]
    if min(tile.shape)<4 or tile.all():
        return
    signature = (tile.shape,np.packbits(tile).tobytes())
    buckets.setdefault(signature,set()).add(value)


_SPLIT_LABEL = re.compile(
    r"(?:图|表|式[（(]|"+FIG_LABEL+r"|"+TABLE_LABEL+r"|(?:equation|eq\.?)[（(]?)"
    r"\d{1,5}[-－‐]$", re.I)


def _wrapped_numbers(lines, groups, width):
    """Count probable chapter/sequence splits. Never rewrite text or field results."""
    count = 0
    for i, ((_, left), (_, right)) in enumerate(zip(lines, lines[1:])):
        if not right[:1].isdecimal() or not _SPLIT_LABEL.search(left[-24:]):
            continue
        y1, end = groups[i]
        y2, start = groups[i+1]
        if (6 <= y2-y1 <= 42 and max(x for x, _, _ in end) > .58*width
                and min(x for x, _, _ in start) < .5*width):
            count += 1
    return count


def _inspect(page, compare=False, *, collect_fonts=False):
    """Page-local data only. Skip location heuristics for rotated pages."""
    pdf, np = _libraries()
    raster = _raster(page)
    glyphs = {}
    left, bottom, right, top = page.get_bbox()
    w, h = page.get_size()
    rotated = bool(page.get_rotation())
    out, unreadable = 0, 0
    points, rows = [], {}
    with closing(page.get_textpage()) as tp:
        n = tp.count_chars()
        if n > 60000:
            raise ValueError("单页超过六万字符，请拆分或简化校样后再检查。")
        from .folio import read_page,clean
        raw = tp.get_text_bounded()
        text = clean(raw)
        raw_lines=[clean(line) for line in raw.splitlines() if line.strip()]
        contents=read_page(tp,(left,bottom,right,top)) if not rotated and not compare else {}
        origin_x, origin_y = ctypes.c_double(), ctypes.c_double()
        for i in range(n):
            value = pdf.raw.FPDFText_GetUnicode(tp, i)
            if not value or value > 0x10FFFF or chr(value).isspace():
                continue
            try:
                l, b, r, t = tp.get_charbox(i)
            except (ValueError, IndexError, pdf.PdfiumError):
                unreadable += 1
                continue
            if not (r > l and t > b):
                continue
            if not compare and not rotated and i<10000 and (0x3400<=value<=0x9fff or 0x20000<=value<=0x323af):
                _sample_glyph(raster,(l,b,r,t),(left,bottom,right,top),value,glyphs,np)
            if l < left - 1 or b < bottom - 1 or r > right + 1 or t > top + 1:
                out += 1
            x, y = (l+r)/2 - left, top - (b+t)/2
            if compare:
                points.append((value, x, y))
            if not rotated and .09*h < y < .92*h:
                # A full stop can sit more than four points below a glyph's
                # centre. Group by text baseline, retaining ink coordinates for QA.
                baseline = y
                if (pdf.raw.FPDFText_GetCharOrigin(tp,i,ctypes.byref(origin_x),ctypes.byref(origin_y))
                        and math.isfinite(origin_y.value) and abs(top-origin_y.value-y)<=max(12,t-b)):
                    baseline = top-origin_y.value
                rows.setdefault(round(baseline), []).append((x, chr(value), y))
    clips=[]
    images,edge,unknown,fonts,overlap,grid = _object_risks(
        page,raster.shape[:2],compare=compare,collect_fonts=collect_fonts,clips=clips)
    out += edge
    unreadable += unknown
    groups = []
    for y in sorted(rows):
        if not groups or y-groups[-1][0] > 4:
            groups.append((y, list(rows[y])))
        else:
            groups[-1][1].extend(rows[y])
    lines = [(round(sum(item[2] for item in row)/len(row)),
              "".join(c for _,c,_ in sorted(row))) for _,row in groups]
    # A low, isolated number at a usual folio position can otherwise mask
    # a genuine short line immediately above it. Keep all ink and text.
    footer_number, candidate = False, None
    if len(lines)>=2:
        y,line = lines[-1]
        if (y>=.84*h and y-lines[-2][0]>=max(20,.035*h)
                and re.fullmatch(r"\d{1,4}",line)):
            xs = [x for x,_,_ in groups[-1][1]]
            center = (min(xs)+max(xs))/2
            if (max(xs)-min(xs)<=.08*w and
                    (abs(center-.5*w)<=.06*w or center<=.18*w or center>=.82*w)):
                footer_number = y>=.875*h
                candidate = (int(line),center/w,y/h)
    return dict(size=(w,h), raster=raster, text=text, points=points, fonts=fonts,
                contents=contents,raw_lines=raw_lines,
                identical_glyphs=max((len(v) for v in glyphs.values()),default=0),
                footer_number=footer_number, folio_candidate=candidate,
                clips=clips,toc_columns=_toc_columns(groups,w),
                reference_wrap=_wrapped_numbers(lines[:-1] if footer_number else lines,groups,w),
                lines=lines, out=out, images=images, unreadable=unreadable, overlap=overlap, grid=grid,
                rotation=page.get_rotation())


_FIELD = re.compile(r"未定义书签|未找到引用源|找不到引用源|错误[!！]|"
                    r"Error!(?:Reference|Bookmark|No(?:table|text|style|sequence))", re.I)
_TITLE = re.compile(r"^(?:第[一二三四五六七八九十百〇零\d]+[章节]|"
                    r"\d+(?:\.\d+){1,8}[\u4e00-\u9fff]|(?:续)?表\d+[-.]\d+|"
                    r"(?:Chapter|Table)\d+)", re.I)


def _cover_rows(data,ink):
    """Count likely front-page labels and nearby long horizontal strokes, never retain their text."""
    if data["rotation"]:
        return set(),0
    h,w=ink.shape
    span=max(12,round(55*w/data["size"][0]))
    seen=set()
    ruled=0
    for y,line in data["lines"]:
        key=cover_label(line)
        if not key or key in seen:
            continue
        seen.add(key)
        scale=h/data["size"][1]
        strip=ink[max(0,int((y-2)*scale)):min(h,int((y+18)*scale))]
        if "____" in line or any(b"\x01"*span in row.tobytes() for row in strip):
            ruled+=1
    return seen,ruled


def _adjacent_folios(first, second):
    return (first is not None and second is not None and second[0]==first[0]+1
            and abs(second[1]-first[1])<=.025 and abs(second[2]-first[2])<=.008)


def _scan_pages(doc, collect_fonts):
    # A slightly raised number needs corroboration on a neighbouring page.
    # Only defer a candidate page. Retain at most one extra raster, never a PDF handle.
    previous, pending = None, None
    for idx in range(len(doc)):
        with closing(doc[idx]) as page:
            data = _inspect(page,collect_fonts=collect_fonts)
        candidate = data.get("folio_candidate")
        confirmed = _adjacent_folios(previous,candidate)
        if pending is not None:
            pending["footer_number"] = confirmed
            yield pending
            pending = None
        previous = candidate
        if candidate and not data["footer_number"] and not confirmed:
            pending = data
        else:
            if confirmed:
                data["footer_number"] = True
            yield data
    if pending is not None:
        yield pending


def scan_pdf(path: Path, *, expect_cover_lines=False, expect_fonts=(), toc_state=None) -> list[dict]:
    """Flag visual risks per physical page; this is not a manual review."""
    _, np = _libraries()
    from .folio import Contents
    contents=Contents(toc_state)
    records, prev_images = [], 0
    first_labels,first_ruled=set(),0
    cover_checked=False
    if (not isinstance(expect_fonts,(list,tuple)) or
            any(not isinstance(n,str) or not _font_key(n) for n in expect_fonts)):
        raise ValueError("请提供非空字体名称 / Expected a non-empty PDF font name.")
    expected = [_font_key(n) for n in expect_fonts]
    observed = set()
    with _pdf(path) as doc:
        for page_no,data in enumerate(_scan_pages(doc,bool(expected)),1):
            contents.add(page_no,data)
            start = len(records)

            def flag(code, actual, expected, detail="", status="待复核"):
                records.append(_record("visual-qa", "VIS."+code, f"第 {page_no} 页",
                                       status, actual, expected, detail, page=page_no))
            observed.update(data["fonts"])
            if data.get("identical_glyphs",0)>=6:
                flag("glyphs",data["identical_glyphs"],"< 6",
                     "多个不同汉字显示为相同图形，疑似缺字。请对照原文、实际字体和本页校样。")
            if data.get("reference_wrap"):
                flag("reference_wrap",data["reference_wrap"],0,
                     "图表或公式编号可能在连字符处断行。核查相邻两行及引用链接范围，保留原编号规则。")
            text, rows, images = data["text"], data["lines"], data["images"]
            if data["footer_number"]:
                rows = rows[:-1]
            ink = data["raster"].min(axis=2) < 238
            height = ink.shape[0]
            inside = ink[int(height*.09):int(height*.92)]
            if page_no<=2:
                labels,ruled=_cover_rows(data,ink)
                if page_no==1:
                    first_labels,first_ruled=labels,ruled
                combined = first_labels | labels
                # A single distinct identity or supervisor field can spill onto
                # page two. Require a strong first page and an explicit form check.
                spill=(expect_cover_lines and len(first_labels)>=3 and bool(first_labels & IDENTITY)
                       and bool((labels-first_labels) & (IDENTITY | {
                           "指导教师","任课教师","指导老师","专业班级","instructor","supervisor"})))
                split=(page_no==2 and len(first_labels)>=2 and len(labels-first_labels)>=2
                       and (len(combined)>=5 or (len(combined)>=4 and bool(combined & IDENTITY))))
                split = split or (page_no==2 and spill)
                if split:
                    flag("cover_split","前两页均有不同的封面字段","确认封面是否应为单页",
                         "请对照前两页与模板，排除有意分开的登记页。")
                if (page_no==1 and len(labels)>=2) or split:
                    cover_checked=True
                    if (expect_cover_lines and ruled<len(labels)) or (split and first_ruled>=2 and not ruled):
                        flag("cover_lines","封面字段附近未检出预期长横线","确认填写线是否完整",
                             "只检查可见长横线，无法判定源文件的下划线属性。")
            if data.get("clips"):
                flag("image_clip",{"max_visible_pct":data["clips"]},"100%",
                     "图像裁剪框显著小于原图，请检查固定行距和有意裁切。")
            if data.get("toc_columns"):
                flag("toc_alignment",data["toc_columns"],"one column",
                     "多行点引导符后的页码右端不同，请复核目录层级。")
            if page_no>1 and any(y<.23*data["size"][1] and re.match(
                    r"^(?:(?:资料|数据|图表|图片)?来源|(?:data)?sources?)[:：]",line,re.I)
                    for y,line in rows[:2] if y==rows[0][0] or rows[0][0]<.115*data["size"][1]):
                flag("source_break","source","same page",
                     "页首出现来源行，请核对是否与上一页的图表分离。")
            if data["overlap"]:
                flag("overlap","前景图像或填充区域与文字重叠","核对文字是否被遮挡",
                     "按绘制顺序和对象边界筛查，透明图像或装饰也可能触发。")
            if data["grid"]:
                flag("grid_edge","多条平行线超出页面裁剪框","核对表格边缘和单元格内容是否完整",
                     "仅检查越界线条，装饰线或有意出血也可能触发。")
            if data["out"]:
                flag("edge", f'{data["out"]} 处文字或图像超出裁剪框',
                     "实际内容完整可见", "出血和有意裁剪也会触发。")
            if data["unreadable"]:
                flag("geometry", data["unreadable"], "核实未读出坐标的字符")
            if data["rotation"]:
                flag("rotation", f'{data["rotation"]}°', "人工复核页内阅读方向",
                     "旋转页跳过行组位置推断。")
            if "\ufffd" in text or "□□" in text:
                flag("glyph", "含替代字符或连续空框", "核实缺字、字体映射与方框用途")
            if _FIELD.search(text):
                flag("field", "疑似域报错文字", "核对 REF、书签、目录与题注域")
            if not np.any(ink):
                flag("blank", "未发现明显墨迹", "确认是否有意留白")
            elif not np.any(inside) and not data["rotation"]:
                flag("body", "仅页边区域有明显墨迹", "确认是否仅有页眉或页脚")
            elif not text:
                flag("nontext", "页面有墨迹，未提取到文字", "目视核对矢量图、扫描件或文字映射")
            elif rows:
                first, last = rows[0][1], rows[-1][1]
                if not images and len(rows) == 1:
                    flag("single", "正文区域仅一个文字行组", "核对分页与孤行")
                if not images and page_no < len(doc) and not np.any(ink[int(height*.38):int(height*.92)]):
                    flag("space", "内容集中于页面上部", "核对章末、强制分页和前置页")
                if len(last) < 48 and _TITLE.match(last) and not re.search(r"[。！？，]$", last):
                    flag("title", "末行疑似标题或表题", "核对是否与下段或表格同页")
                if prev_images and re.match(r"^(图|Fig\.?|Figure)\d+", first, re.I) and not images:
                    flag("caption", "页首疑似上一页图片的图题", "核对图片与图题是否同页")
                if not images and len(last) <= 2 and rows[-1][0] > .75*data["size"][1]:
                    flag("tail", "末行仅一至两个字符", "核对孤字、编号或表格末行")
            if len(records) == start:
                flag("page", f"{len(rows)} 个文字行组，{images} 幅较大图片",
                     "未命中自动筛查条件", "仍需目视复核遮挡、图表细节和分页。", "通过")
            prev_images = images
    records.extend(contents.findings())
    for index,name in enumerate(expected,1):
        found = name in observed
        records.append(_record("visual-qa","VIS.font","全文",
                               "通过" if found else "待复核" if observed else "未实测",
                               "检出指定字体" if found else "未检出指定字体" if observed else "未读取到字体名",
                               f"预期字体 #{index}",
                               "按参数顺序核对 PDF 字体名。别名、转曲或字体替换均可能导致差异。"))
    if expect_cover_lines and not cover_checked:
        records.append(_record("visual-qa","VIS.cover_unknown","第 1 页","未实测",
                               "未定位足够的封面字段","手工核对封面填写线"))
    return records


def _compare(x, y):
    _, np = _libraries()
    notes = []
    if x["rotation"] != y["rotation"] or any(abs(a-b)>1 for a,b in zip(x["size"], y["size"])):
        notes.append("纸张尺寸或方向不同")
    if x["text"] != y["text"]:
        a, b = x["text"], y["text"]
        pos = next((i for i,(l,r) in enumerate(zip(a,b)) if l != r), min(len(a),len(b)))
        notes.append(f"去空白后第 {pos+1} 个字符起不同，可能是提取顺序或换页变化")
    if x["fonts"] != y["fonts"]:
        notes.append("字体集合有差异，核实替代字体及别名")
    if x["unreadable"] or y["unreadable"]:
        notes.append("部分字形位置或字体未读出")
    if x["points"] and [a[0] for a in x["points"]] == [a[0] for a in y["points"]]:
        shift = max(max(abs(a[1]-b[1]), abs(a[2]-b[2])) for a,b in zip(x["points"], y["points"]))
        if shift > 1.5:
            notes.append(f"对应字符中心最大单轴偏移 {shift:.2f} pt")
    a, b = x["raster"], y["raster"]
    if a.shape == b.shape:
        ink = (a.min(axis=2) < 238) | (b.min(axis=2) < 238)
        changed = (np.abs(a.astype(np.int16)-b) > 48).any(axis=2) & ink
        delta = np.count_nonzero(changed) / max(np.count_nonzero(ink), 1)
        if delta > .1:
            notes.append(f"墨迹差异 {delta:.1%}，检查字形、颜色与位置")
    else:
        notes.append("栅格尺寸不同，需并排复核")
    return "。".join(notes)


def compare_pdf(a: Path, b: Path) -> list[dict]:
    """Compare two supplied proofs. Provenance of renderers cannot be inferred."""
    results = []
    with _pdf(a) as left, _pdf(b) as right:
        if _digest(a) == _digest(b):
            return [_record("compatibility", "COMP.same", "两份校样", "未实测",
                            "两份 PDF 字节相同", "请另行导出第二份独立校样",
                            "相同副本不足以证明两个排版环境的一致性。")]
        for i in range(max(len(left), len(right))):
            if i >= min(len(left),len(right)):
                notes = "第二份校样缺页" if i >= len(right) else "第二份校样增页"
            else:
                with closing(left[i]) as p, closing(right[i]) as q:
                    notes = _compare(_inspect(p, True), _inspect(q, True))
            results.append(_record("compatibility", "COMP.page", f"第 {i+1} 页",
                                   "待复核" if notes else "通过", notes or "未发现明显差异",
                                   "同源校样文字、方向、位置和可见内容一致",
                                   "按物理页比较，不能据此验证导出工具身份。", page=i+1))
    return results


def _word_records(data, exported_pages=None):
    pages = data["pages"]
    ok = data["stable"] and exported_pages in (None, pages)
    verdict = "通过" if ok else "待复核"
    summary = f"Word {data['version']}，重开后 {pages} 页"
    if exported_pages is not None:
        summary += f"，PDF {exported_pages} 页，已在临时副本刷新常用域"
    summary += "，结构统计稳定" if data["stable"] else "，结构统计发生变化"
    fields = data["fields"]
    findings = [
        _record("compatibility", "WORD.reopen", "Word 保存副本并重开", verdict, summary,
                "物理页数、目录内容和主要对象计数稳定",
                "仅验证本机当前 Word 环境。导出校样时对临时副本的刷新不会写回源文件。"),
        _record("visual-qa", "WORD.fields", "Word 域", "待复核" if any(fields.values()) else "通过",
                f"疑似报错 {fields['errors']}，无目标引用 {fields['unresolved']}，锁定域 {fields['locked']}",
                "无常见域报错、失效目标，锁定域用途明确"),
    ]
    if data.get("printRefresh"):
        findings.append(_record("visual-qa","WORD.print","Word 域","待复核",
                                "打印前更新域已开启","核对校样和重开后的域结果"))
    if data.get("table_coverage_unknown"):
        findings.append(_record("visual-qa","WORD.tableCoverage","Word 表格","未实测",
                                "未能逐表对应 XML 表号与物理页","人工核对表格范围和分页"))
    for table in data["spans"]:
        rows = "、".join(map(str, table["rows"])) or "未能可靠定位"
        findings.append(_record("visual-qa", "WORD.table", f"Word 第 {table['number']} 张表", "待复核",
                                f"物理页 {table['first']} 至 {table['last']}，后续页首行序号 {rows}",
                                "复核重复表头、行边界和续表题",
                                "合并单元格或行内分页可能影响行号定位。", page=table["first"]))
    findings[0]["measured_tables"] = data.get("measured", [])
    return findings


def _preflight(parts, root):
    """Refuse high-risk active content even on the trusted Office route."""
    from .package import W, blockers, hazards, parse
    if blockers(parts, root) or "外部资源关系" in hazards(parts, root):
        raise ValueError("含签名、保护、修订或外部资源的文档，请先在受信任环境中人工处理。")
    external = re.compile(r"^\s*(?:DDEAUTO|DDE|INCLUDETEXT|INCLUDEPICTURE|"
                          r"DATABASE|LINK|RD|IMPORT|MACROBUTTON)\b", re.I | re.M)
    for name, data in parts.items():
        if name.lower().startswith("word/activex/"):
            raise ValueError("含 ActiveX 控件的文档请人工处理。")
        if not (name.startswith("word/") and name.lower().endswith(".xml")):
            continue
        story = root if name == "word/document.xml" else parse(data)
        if any(n.tag in (W+"object", W+"altChunk") for n in story.iter()):
            raise ValueError("含嵌入对象或外部内容块，无法在保留 Word 链接设置时可靠预检。")
        # Keep adjacent instruction runs together. A field can be split across runs.
        tokens = []
        for n in story.iter():
            if n.tag == W+"fldChar":
                tokens.append("\n")
            elif n.tag == W+"instrText":
                tokens.append(n.text or "")
            elif n.tag == W+"fldSimple":
                tokens.extend(["\n", n.get(W+"instr",""), "\n"])
        if external.search("".join(tokens)):
            raise ValueError("文档可能含外部数据或宏调用域，禁止自动打开。")


def _word_exited(pid, created, wait_ms=120000):
    """Read-only process handle. PID reuse must not implicate another session."""
    import ctypes as ct
    from ctypes import wintypes as win
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [win.DWORD, win.BOOL, win.DWORD]
    kernel.OpenProcess.restype = win.HANDLE
    kernel.CloseHandle.argtypes = [win.HANDLE]
    kernel.GetProcessTimes.argtypes = [win.HANDLE] + [ct.POINTER(win.FILETIME)]*4
    kernel.WaitForSingleObject.argtypes = [win.HANDLE, win.DWORD]
    handle = kernel.OpenProcess(0x100000 | 0x1000, False, pid)  # synchronize, query limited
    if not handle:
        return ct.get_last_error() == 87  # no process with this ID
    try:
        times = [win.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(handle, *(ct.byref(t) for t in times)):
            return False
        started = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
        return started != created or kernel.WaitForSingleObject(handle, wait_ms) == 0
    finally:
        kernel.CloseHandle(handle)


def _exit_detail(work):
    try:
        owner = json.loads((work/"owner.json").read_text(encoding="utf-8-sig"))
        pid, created = int(owner["pid"]), int(owner["created"])
        if _word_exited(pid, created):
            return ""
        return f"未确认本次 Word 已退出，PID {pid}，创建时间 FILETIME {created}。请核对实例和打开的文档，未强制关闭 Word。"
    except (OSError, ValueError, KeyError, TypeError):
        try:
            data=json.loads((work/"activation.json").read_text(encoding="utf-8-sig"))
            suspects=[(int(v["pid"]),int(v["created"])) for v in data["candidates"][:8]]
            live=[f"PID {pid} (FILETIME {stamp})" for pid,stamp in suspects
                  if pid>0 and stamp>0 and not _word_exited(pid,stamp,wait_ms=0)]
            if live:
                return ("启动阶段发现新隐藏实例 "+", ".join(live)+
                        "。归属未确认，未关闭。请核对进程和文档，避免连续重试。"
                        " Word activation failed. Inspect these unconfirmed processes before retrying.")
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return "未取得可靠的 Word 实例记录，请检查是否有残留进程。"


def _run_worker(command, work, timeout=480, grace=15):
    # Files avoid waiting forever for a pipe inherited by a blocked COM server.
    log = work/"worker.log"
    failure = ""
    with log.open("xb") as errors:
        proc = subprocess.Popen(command, cwd=work, stdout=subprocess.DEVNULL, stderr=errors,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            proc.wait(timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            failure = "Word 导出超时" if isinstance(exc,subprocess.TimeoutExpired) else "Word 导出已中断"
            try:
                (work/"cancel").touch()
                proc.wait(timeout=grace)
            except (OSError, subprocess.TimeoutExpired, KeyboardInterrupt):
                proc.kill()  # only our PowerShell child, never WINWORD
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired as err:
                    raise RuntimeError(f"未确认工作脚本已退出。{_exit_detail(work)}") from err
                failure += "，等待清理超时，已停止工作脚本"
    detail = _exit_detail(work)
    if failure or proc.returncode or detail:
        marker = work/"step.txt"
        stage = marker.read_text(encoding="utf-8-sig",errors="replace").strip() if marker.exists() else "startup"
        with log.open("rb") as fd:
            message = fd.read(1400).decode("mbcs" if os.name=="nt" else "utf-8","replace")[:700]
        raise RuntimeError(f"{failure or '本机 Word 未完成导出或退出检查'}，步骤 {stage}。{detail}\n{message}")


def _word_job(src, output, fmt, delivery=None):
    from .package import read_package
    src, output = Path(src), Path(output)
    if src.suffix.lower() not in {".doc", ".docx"} or output.suffix.lower() != "." + fmt:
        raise ValueError("仅从可信 DOC、DOCX 生成独立的 PDF 校样或 DOCX 副本。")
    if any(str(p).startswith("\\\\") for p in (src, output)):
        raise ValueError("请使用本地普通文件路径。")
    if output.exists() or output.is_symlink() or src.resolve() == output.resolve():
        raise FileExistsError("输出文件已存在，拒绝覆盖。")
    if not src.is_file() or src.stat().st_size > 256 * 1024**2:
        raise ValueError("缺少有效 Word 文件或文件超过 256 MiB。")
    if os.name != "nt":
        raise RuntimeError("此功能需要 Windows 与桌面 Word。其他环境请提供已导出的 PDF。")
    if any(str(p.resolve()).startswith("\\\\") or ":" in str(p.resolve())[2:] for p in (src,output)):
        raise ValueError("请使用本地普通文件路径。")
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).with_name("render_word.ps1").resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.resolve().parent, prefix="word-proof-",
                                     ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        source_copy = work / ("source" + src.suffix.lower())
        shutil.copyfile(src, source_copy)
        if source_copy.suffix == ".docx":
            parts, root, _ = read_package(source_copy)
            _preflight(parts, root)
            if delivery is not None:
                from .delivery import _anchors
                from .package import write_package
                bindings=_anchors(root)
                (work/"bindings.json").write_text(json.dumps(bindings),encoding="ascii")
                marked=work/"marked.docx"
                write_package(marked,parts,root)
                marked.replace(source_copy)
        else:
            with source_copy.open("rb") as f:
                if f.read(8) != bytes.fromhex("D0 CF 11 E0 A1 B1 1A E1"):
                    raise ValueError("未识别为二进制 DOC，请先在 Word 中核实。")
        _run_worker([str(exe), "-NoProfile", "-NonInteractive", "-File", str(script),
                     "-InputCopy", str(source_copy), "-Format", fmt], work)
        state = json.loads((work / "state.json").read_text(encoding="utf-8-sig"))
        if delivery is not None:
            delivery.update(toc_lines=state["tocLines"],positions=state["positions"],tables=state["tables"])
            from . import number_labels
            if number_labels.capture(root):
                # Word saved and reopened this private, field-refreshed copy.
                # Never merge the rewritten package into the user's document.
                _,refreshed,_=read_package(source_copy)
                delivery["number_readings"]=number_labels.capture(refreshed)
        if source_copy.suffix == ".docx":
            from .package import W
            # Word numbers tables in its main story. Do not assume identity
            # if a wrapper or nested table changes the source enumeration.
            direct = root.find(W+"body").findall(W+"tbl")
            if (len(direct) != len(list(root.iter(W+"tbl"))) or
                    state.get("measured") != list(range(1,len(direct)+1))):
                state["measured"] = []
                if direct:
                    state["table_coverage_unknown"] = True
        if fmt == "pdf":
            result = work / "proof.pdf"
            with _pdf(result) as doc:
                findings = _word_records(state, len(doc))
        else:
            result = work / "saved.docx"
            read_package(result)
            findings = _word_records(state)
        # On Windows os.rename atomically refuses an existing destination.
        os.rename(result, output)
    return findings


def render_word(src: Path, out_pdf: Path, *, delivery=None) -> list[dict]:
    """Use only with explicit consent for a trusted, local file."""
    _libraries()
    if delivery is not None or Path(src).suffix.lower()!=".docx":
        return _word_job(src,out_pdf,"pdf",delivery)
    from .package import read_package
    from .styles import Styles
    from .roles import classify
    from .delivery import source_checks
    from .toc import refreshed_labels
    parts,root,_=read_package(Path(src))
    rows,_=classify(root,Styles(parts))
    state={}
    findings=_word_job(src,out_pdf,"pdf",state)
    from . import number_labels
    number_labels.check(root,state,findings)
    from .quality import references
    findings.extend(references(root,rows))
    positions={v["paragraph"]:(v["objectPage"],v["sourcePage"]) for v in state["positions"]}
    findings.extend(source_checks(root,positions))
    findings.extend(refreshed_labels(root,rows,state["toc_lines"])[0])
    from .folio import bind
    bind(state,parts,root,rows)
    findings.extend(scan_pdf(out_pdf,toc_state=state))
    return findings


def convert_word(src: Path, out_docx: Path) -> list[dict]:
    """Use only with explicit consent for a trusted, local file."""
    return _word_job(src, out_docx, "docx")
