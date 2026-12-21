"""One explicit, unique text paragraph -> one editable native Office equation.

Office mode requires a trusted local MML2OMML.XSL. Neither mode invokes TeX, a
shell or a network client. Source expressions cannot select a stylesheet.
"""
from __future__ import annotations

from copy import deepcopy
import os
from pathlib import Path
import re
import shutil

from lxml import etree as ET

from .package import W, M, blockers, parse


_MML = "{http://www.w3.org/1998/Math/MathML}"
_XSL = "{http://www.w3.org/1999/XSL/Transform}"
_ATOMS = {"mi", "mo", "mn", "mtext", "ms", "mspace"}
_CONTAINERS = {
    "math", "mrow", "msqrt", "mstyle", "mfenced", "mphantom", "mpadded",
    "mtable", "mtr", "mtd", "menclose", "mmultiscripts", "mprescripts", "none",
}
_ARITY = {
    "mfrac": 2, "mroot": 2, "msup": 2, "msub": 2, "msubsup": 3,
    "mover": 2, "munder": 2, "munderover": 3,
}
_RISK = re.compile(
    r"\\(?:input|include(?:graphics)?|usepackage|documentclass|write|read|openin|openout|"
    r"immediate|special|directlua|href|url|verb|def|edef|gdef|let|csname|catcode|"
    r"providecommand|newcommand|renewcommand|newenvironment|require|html\w*)"
    r"(?![a-zA-Z])", re.I)


def libreoffice_math():
    """Read files beside the PATH launcher. Never execute it or return local paths."""
    launcher = shutil.which("soffice") or shutil.which("libreoffice")
    if not launcher:
        return "not_found"
    try:
        program = Path(launcher).resolve(strict=True).parent
        if not any((program/n).is_file() for n in ("soffice.bin","soffice.exe")):
            return "unknown"
        # Linux distributions commonly package Writer and Math separately.
        if (program/"libsmlo.so").is_file() or (program/"smlo.dll").is_file():
            return "component_found"
        if (program/"libswlo.so").is_file() or (program/"swlo.dll").is_file():
            return "component_missing"
    except (OSError,RuntimeError):
        pass
    return "unknown"


def _stylesheet():
    override = os.environ.get("WORDSKILL_MML2OMML_XSL")
    if override:
        path = Path(override)
        if (not path.is_absolute() or str(path).startswith("\\\\")
                or path.name.lower() != "mml2omml.xsl" or not path.is_file()):
            raise ValueError("请将 WORDSKILL_MML2OMML_XSL 指向本机可信 Office 的 MML2OMML.XSL 绝对路径。")
        return path
    for key in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        if not os.environ.get(key):
            continue
        base = Path(os.environ[key]) / "Microsoft Office"
        for folder in (base / "root", base):
            for version in ("Office16", "Office15", "Office14"):
                path = folder / version / "MML2OMML.XSL"
                if path.is_file():
                    return path
    raise RuntimeError("缺少本地 Office 的 MML2OMML.XSL。请配置可信安装路径，或选用 --math-engine portable 处理基础 MathML。")


def _parse_source(source):
    path = Path(source)
    kind = path.suffix.lower()
    if kind not in {".mml", ".mathml", ".xml", ".tex", ".latex"}:
        raise ValueError("公式仅接受 .mml、.mathml、.xml、.tex 或 .latex 文件。")
    if str(path).startswith("\\\\") or not path.is_file():
        raise ValueError("请选择本机上的单条独立公式文件。")
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if not raw.strip() or len(raw) > 65536:
        raise ValueError("公式文件为空或超过 64 KiB。")
    source_type = "MathML"
    if kind in {".tex", ".latex"}:
        source_type = "LaTeX"
        expression = raw.decode("utf-8-sig").strip()
        if (len(expression) > 4096 or _RISK.search(expression) or "\x00" in expression
                or expression.startswith(("$", r"\[", r"\("))):
            raise ValueError("仅接受最多 4096 字符的数学表达式，请去掉外层定界符、引入语句和宏。")
        try:
            from latex2mathml.converter import convert
        except ImportError as exc:
            raise RuntimeError("LaTeX 转换需可选依赖 latex2mathml。也可以直接提供 MathML。") from exc
        try:
            raw = convert(expression).encode("utf-8")
        except Exception as exc:
            raise ValueError("LaTeX 无法解析，请简化为单条数学表达式。") from exc
        if len(raw) > 262144:
            raise ValueError("转换后的 MathML 超过 256 KiB。")
    try:
        math = parse(raw)
    except ET.XMLSyntaxError as exc:
        raise ValueError("公式 XML 解析失败，请提供有效的显示型 MathML。") from exc
    if math.tag != _MML+"math":
        raise ValueError("需要带 MathML 命名空间的单个 math 根元素。")
    for i, node in enumerate(math.iter()):
        if i >= 2000 or len(list(node.iterancestors())) > 64:
            raise ValueError("单条公式过于复杂，请拆分后处理。")
        if not isinstance(node.tag, str) or not node.tag.startswith(_MML):
            raise ValueError("公式包含外部元素、注释或处理指令。")
        key = ET.QName(node).localname
        if key not in _ATOMS | _CONTAINERS | _ARITY.keys() or (key == "math" and node != math):
            raise ValueError("含暂不支持的 MathML 元素，请提交纯显示型公式。")
        if ((key in _ARITY and len(node) != _ARITY[key]) or (key in _ATOMS and len(node))
                or (key not in _ATOMS and (node.text or "").strip()) or (node.tail or "").strip()):
            raise ValueError("MathML 元素层次或参数数量异常。")
        if any(ET.QName(attr).localname.lower() in {"href", "src", "style", "altimg", "base"}
               or ET.QName(attr).localname.lower().startswith("on") for attr in node.attrib):
            raise ValueError("公式含链接、外部资源、脚本或内联样式。")
        if source_type == "LaTeX" and re.search(r"\\[a-zA-Z]+", node.text or ""):
            raise ValueError("解析后仍有未识别的 LaTeX 命令，请检查公式。")
    return math, source_type


def _portable(math):
    """Translate a small presentation-MathML grammar. Reject unsupported notation rather than dropping it."""
    result=ET.Element(M+"oMath",nsmap={"m":M[1:-1]})
    structures={
        "mfrac":("f",("num","den")), "msup":("sSup",("e","sup")),
        "msub":("sSub",("e","sub")), "msubsup":("sSubSup",("e","sub","sup")),
    }
    def emit(src,dst):
        tag=ET.QName(src).localname
        if src.attrib and not (tag=="math" and dict(src.attrib)=={"display":"block"}):
            raise ValueError("portable 模式不支持该 MathML 属性 / Unsupported MathML attribute")
        if tag in ("math","mrow","msqrt","mroot") and not len(src):
            raise ValueError("MathML 空表达式 / Empty expression")
        if tag in ("math","mrow"):
            for child in src:
                emit(child,dst)
        elif tag in ("mi","mn","mo","mtext"):
            val=src.text or ""
            if not val.strip() or any(c in val for c in "\r\n\t") or val!=val.strip():
                raise ValueError("portable 模式不支持空白标记 / Unsupported spacing")
            run=ET.SubElement(dst,M+"r")
            if tag=="mtext":
                ET.SubElement(ET.SubElement(run,M+"rPr"),M+"nor")
            ET.SubElement(run,M+"t").text=val
        elif tag in structures:
            name,slots=structures[tag]
            obj=ET.SubElement(dst,M+name)
            for child,slot in zip(src,slots,strict=True):
                emit(child,ET.SubElement(obj,M+slot))
        elif tag in ("msqrt","mroot"):
            obj=ET.SubElement(dst,M+"rad")
            if tag=="msqrt":
                props=ET.SubElement(obj,M+"radPr")
                ET.SubElement(props,M+"degHide",{M+"val":"1"})
            degree=ET.SubElement(obj,M+"deg")
            base=ET.SubElement(obj,M+"e")
            if tag=="mroot":
                emit(src[1],degree)
                emit(src[0],base)
            else:
                for child in src:
                    emit(child,base)
        else:
            raise ValueError("portable 模式不支持 / Unsupported MathML: "+tag)
    emit(math,result)
    return result


def _convert(math):
    path = _stylesheet()
    if path.stat().st_size > 4 * 1024**2:
        raise ValueError("本地转换样式表大小异常。")
    try:
        sheet = parse(path.read_bytes())
        if (sheet.tag != _XSL+"stylesheet"
                or any(x.tag in {_XSL+"import", _XSL+"include"} for x in sheet.iter())):
            raise ValueError("要求完整的本地 Office 公式转换样式表。")
        transform = ET.XSLT(sheet, access_control=ET.XSLTAccessControl.DENY_ALL)
        result = transform(math).getroot()
    except ET.LxmlError as exc:
        raise ValueError("本地公式转换失败，请核实样式表及输入表达式。") from exc
    if result is None or result.tag not in (M+"oMath", M+"oMathPara"):
        raise ValueError("转换器未生成原生公式。")
    equations = list(result.iter(M+"oMath"))
    if len(equations) != 1 or not any((n.text or "").strip() for n in result.iter(M+"t")):
        raise ValueError("转换结果须为一条非空原生公式。")
    equation = equations[0]
    if any(not isinstance(n.tag,str) or not n.tag.startswith((M,W)) for n in equation.iter()):
        raise ValueError("公式结果含未知命名空间。")
    for src, target in (("mfrac", "f"), ("msqrt", "rad"), ("mroot", "rad")):
        if sum(1 for _ in math.iter(_MML+src)) > sum(1 for _ in equation.iter(M+target)):
            raise ValueError("分式或根式转换不完整，请在 Word 中手工录入。")
    return deepcopy(equation)


def _target(root, placeholder):
    if (not isinstance(placeholder, str) or not placeholder.strip()
            or len(placeholder)>128 or any(c in placeholder for c in "\n\r\t")):
        raise ValueError("请提供唯一、完整、单行的公式占位符。")
    body = root.find(W+"body")
    hits = [p for p in body.iter(W+"p")
            if "".join(n.text or "" for n in p.iter(W+"t")) == placeholder]
    if len(hits) != 1 or hits[0].getparent() != body:
        raise ValueError("公式占位符须独占正文顶层段落且仅出现一次。")
    target = hits[0]
    if (any(n.tag not in {W+"pPr",W+"r"} for n in target)
            or any(c.tag not in {W+"rPr",W+"t"} for r in target.findall(W+"r") for c in r)):
        raise ValueError("含书签、控件、换行、批注或域的公式槽位不能自动替换。")
    depth = 0
    for node in body.iter():
        if node == target:
            break
        if node.tag == W+"fldChar":
            phase = node.get(W+"fldCharType")
            depth += (phase == "begin") - (phase == "end")
    if depth:
        raise ValueError("公式占位符位于跨段域或未闭合域内。")
    return body.findall(W+"p").index(target)+1, target


def insert_math(parts, root, placeholder, source_path: Path, *, engine="office") -> list[dict]:
    """Replace only an isolated exact match, after all conversion checks pass."""
    if blockers(parts, root):
        raise ValueError("须先处理签名、保护或修订。")
    index, paragraph = _target(root, placeholder)
    math, source_type = _parse_source(source_path)
    if engine not in ("office","portable"):
        raise ValueError("未知公式转换模式")
    if engine=="portable" and source_type!="MathML":
        raise ValueError("portable 仅支持基础 MathML / MathML only")
    equation = _portable(math) if engine=="portable" else _convert(math)
    for run in paragraph.findall(W+"r"):
        paragraph.remove(run)
    paragraph.append(equation)
    common = {"module": "equations", "engine":engine, "location": f"正文第 {index} 段"}
    records = [
        dict(**common, code="equations.insert", status="已修复",
             actual=f"{source_type} 已转为 1 条 m:oMath", expected="可编辑 Word 原生公式",
             detail="保留段落属性，未自动添加公式编号。"),
        dict(**common, code="equations.meaning", status="待复核",
             actual="已检查公式结构", expected="逐项核对上下标、符号、分式和矩阵",
             detail="语法转换不能证明数学含义相同。"),
    ]
    if engine=="portable":
        state=libreoffice_math()
        records.append(dict(**common, code="equations.render", status="未实测",
                            libreoffice_math=state, actual="未验证公式渲染",
                            expected="核对目标软件导出的公式校样",
                            detail=("未找到 LibreOffice Math 组件，导出可能缺少公式。请补齐匹配版本并复测。"
                                    if state=="component_missing" else
                                    "使用 LibreOffice 时请核实 Math 组件，并用 math_probe.py 检查导出。")))
    return records
