"""Open Word packages without extracting to disk. Never modify the input path."""
import hashlib
import io
import re
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile, ZIP_DEFLATED, ZIP_STORED

from lxml import etree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
M = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
MAIN = "word/document.xml"
MAX_SIZE = 256 << 20


def parse(blob):
    tree = ET.fromstring(blob, parser=ET.XMLParser(
        resolve_entities=False, load_dtd=False, no_network=True, recover=False, huge_tree=False))
    if tree.getroottree().docinfo.doctype:
        raise ValueError("不处理含 DTD 的 XML")
    return tree


def xml(node):
    return ET.tostring(node, encoding="UTF-8", xml_declaration=True, standalone=True)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_package(source):
    source = Path(source)
    if source.suffix.lower() not in (".docx", ".dotx"):
        raise ValueError("输入须为 DOCX 或 DOTX。旧版 DOC 请先用可信软件另存为 DOCX。")
    if source.stat().st_size > MAX_SIZE:
        raise ValueError("文件超过 256 MiB 安全上限")
    blob = source.read_bytes()
    if blob.startswith(b"\xd0\xcf\x11\xe0"):
        raise ValueError("加密文档或旧式复合文件，请先自行解密或转换")
    parts = {}
    seen = set()
    try:
        with ZipFile(io.BytesIO(blob)) as archive:
            entries = archive.infolist()
            if len(entries) > 6000 or sum(e.file_size for e in entries) > MAX_SIZE:
                raise ValueError("解压后超过 256 MiB 或 6000 个部件")
            for e in entries:
                name = e.filename
                if (e.flag_bits & 1 or e.compress_type not in (ZIP_DEFLATED, ZIP_STORED)
                        or name.casefold() in seen or name.startswith("/")
                        or "\\" in name or ":" in name or ".." in name.split("/")):
                    raise ValueError("含加密、重名、非法路径或不支持的压缩部件")
                seen.add(name.casefold())
                if not e.is_dir():
                    parts[name] = archive.read(e)
    except BadZipFile as exc:
        raise ValueError("文件损坏、加密或不是 Word OOXML 包") from exc
    if not {MAIN, "[Content_Types].xml", "_rels/.rels"} <= parts.keys():
        raise ValueError("缺少 Word 主文档或包关系")
    for key, data in parts.items():
        if key.lower().endswith((".xml", ".rels")):
            parse(data)
    root = parse(parts[MAIN])
    if root.tag != W + "document" or root.find(W + "body") is None:
        raise ValueError("未识别的命名空间或文档结构，暂不处理 Strict OOXML")
    if (any(k.lower().endswith(("vbaproject.bin", "vbadata.xml")) for k in parts)
            or b"macroenabled" in parts["[Content_Types].xml"].lower()):
        raise ValueError("不处理含 VBA 的文档")
    return parts, root, sha(blob)


def blockers(parts, root):
    issues = []
    if any(k.lower().startswith("_xmlsignatures/") for k in parts):
        issues.append("电子签名")
    if "word/settings.xml" in parts:
        settings = parse(parts["word/settings.xml"])
        for k in ("documentProtection", "writeProtection", "trackRevisions"):
            node = settings.find(W + k)
            if node is not None and node.get(W + ("enforcement" if k == "documentProtection" else "val"), "1") not in ("false","off","0"):
                issues.append(k)
    tags = {W + k for k in "ins del moveFrom moveTo rPrChange pPrChange sectPrChange tblPrChange trPrChange tcPrChange".split()}
    if any(v.tag in tags for v in root.iter()):
        issues.append("未决修订")
    if any(v.tag in tags for k, data in parts.items() if re.fullmatch(
            r"word/(header\d*|footer\d*|footnotes|endnotes)\.xml", k) for v in parse(data).iter()):
        issues.append("附属部件有未决修订")
    return issues


def hazards(parts, root):
    """Return counts only, never external targets or private text."""
    counts = {}
    for label, tag in (("浮动锚点", "anchor"), ("文本框", "txbxContent"), ("嵌入对象", "object"),
                       ("内容控件", "sdt"), ("外部内容块", "altChunk"), ("分栏", "cols"),
                       ("手动分页", "br"), ("框架", "framePr")):
        items = root.xpath(".//*[local-name()=$k]", k=tag)
        if tag == "cols":
            items = [e for e in items if e.get(W+"num", "1") != "1" or len(e) > 1]
        if tag == "br":
            items = [e for e in items if e.get(W+"type") == "page"]
        if items:
            counts[label] = len(items)
    links = sum(1 for k, data in parts.items() if k.endswith(".rels")
                for e in parse(data) if e.get("TargetMode") == "External"
                and not e.get("Type", "").endswith("/hyperlink"))
    if links:
        counts["外部资源关系"] = links
    return counts


def signature(root):
    tags = {W + k for k in ("bookmarkStart","bookmarkEnd","drawing","pict","object","commentRangeStart",
            "footnoteReference","endnoteReference","hyperlink","fldSimple","fldChar","instrText","sdt","tbl","tc","tr")}
    tags.update(W+k for k in ("commentRangeEnd","commentReference","permStart","permEnd"))
    # Capture both bookmark ID and name, internal anchors, field switches and
    # relationship references nested below drawings, not just outer tag counts.
    result = Counter((n.tag, tuple(sorted(n.attrib.items())), n.text if n.tag==W+"instrText" else None)
                     for n in root.iter() if n.tag in tags)
    def digest(node):
        return sha(ET.tostring(node,method="c14n",exclusive=True))
    for node in root.iter(W+"drawing",W+"pict",W+"object"):
        result[(node.tag,digest(node))]+=1
    return result, [digest(n) for n in root.iter(M+"oMath")], [n.text for n in root.iter(M+"t")]


def guard(before, after, original, result, structural, *, preserve_text=False):
    a, math, symbols = signature(original)
    b, new_math, new_symbols = signature(result)
    if a - b or math != new_math or symbols != new_symbols:
        raise ValueError("校验发现域、书签、表格、公式或其他受保护对象损失，已停止输出")
    if before.keys() - after.keys():
        raise ValueError("文档部件缺失")
    for k, data in before.items():
        if data == after[k] or k == MAIN:
            continue
        if not structural or k.startswith(("word/media/", "word/embeddings/", "word/comments", "customXml/")):
            raise ValueError("检测到超出授权范围的部件变更")
        if k in ("word/footnotes.xml", "word/endnotes.xml"):
            if [e.text for e in parse(data).iter(W+"t")] != [e.text for e in parse(after[k]).iter(W+"t")]:
                raise ValueError("脚注或尾注文字变化")
        if k.lower().endswith(".rels"):
            old = Counter((n.tag,tuple(sorted(n.attrib.items()))) for n in parse(data) if isinstance(n.tag,str))
            current = [n for n in parse(after[k]) if isinstance(n.tag,str)]
            if (old - Counter((n.tag,tuple(sorted(n.attrib.items()))) for n in current)
                    or len({n.get("Id") for n in current}) != len(current)):
                raise ValueError("已有关系丢失、目标变化或关系 ID 重复")
    if not structural or preserve_text:
        def tokens(doc):
            names = {W+t for t in ("t","tab","br","cr","sym","instrText","delText")}
            return [(n.tag,n.text,sorted(n.attrib.items())) for n in doc.iter() if n.tag in names
                    and not any(a.tag in (W+"pPr", W+"rPr") for a in n.iterancestors())]
        if tokens(original) != tokens(result):
            raise ValueError("纯格式模式检测到文字、域或换行变化")


def write_package(path, parts, root):
    parts[MAIN] = xml(root)
    write_parts(path,parts)


def write_parts(path,parts):
    """Allow a styles-only edit to preserve the main story byte for byte."""
    with ZipFile(path, "x", ZIP_DEFLATED) as z:
        for k, data in parts.items():
            z.writestr(k, data)
