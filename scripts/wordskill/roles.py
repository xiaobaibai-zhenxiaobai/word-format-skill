"""Paragraph roles. Only direct children of w:body are indexed."""
import re
from .package import W, M
from .conventions import REFERENCE_HEADINGS, TABLE_LABEL, FIG_LABEL

TITLES = {"摘要":"zh-title", "中文摘要":"zh-title", "abstract":"en-title",
          "英文摘要":"en-title", "目录":"toc-title", "contents":"toc-title",
          "tableofcontents":"toc-title"}
BIB = REFERENCE_HEADINGS
BACK = BIB | {"致谢", "谢辞", "附录", "acknowledgements", "acknowledgments", "appendix"}
BASE = set("zh-title en-title toc-title zh en zh-keywords en-keywords toc back ref body figure table equation inline image title source skip".split())
BASE.update(f"h{i}" for i in range(1,10))
LOCKED = {"skip","image","toc"}
HEADING = re.compile(r"^(?:heading|标题|標題|überschrift|titre|título|titolo|見出し)([1-9])$")
DECIMAL = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){1,8})(?:\s+|(?=[\u4e00-\u9fff]))(.+)")
UNIT = re.compile(r"^(?:(?:千|万|亿|百万|千万)?元|万股|亿美元|个百分点|倍|天|年|小时|千克|毫米|厘米|千米|kg\b|mm\b|million\b)",re.I)


def role_ok(role):
    return isinstance(role,str) and (role in BASE or bool(re.fullmatch(r"custom-[\w-]{1,42}",role)))


def key(s):
    return re.sub(r"[\s　]+","",s).casefold().strip("：:")


def text(p):
    return "".join(t.text or "" for t in p.iter(W+"t")).strip()


def classify(root, styles, mapping=None):
    mapping = mapping or {}
    if not isinstance(mapping,dict) or set(mapping) - {"paragraphs","styles","source_sha256","protect_through"}:
        raise ValueError("映射仅支持 paragraphs、styles、protect_through 和 source_sha256")
    ps = root.find(W+"body").findall(W+"p")
    by_id, by_style = mapping.get("paragraphs",{}), mapping.get("styles",{})
    protected = mapping.get("protect_through",0)
    if type(protected) is not int or not 0 <= protected <= len(ps):
        raise ValueError("protect_through 必须是正文顶层段落范围内的整数")
    if not isinstance(by_id,dict) or not isinstance(by_style,dict):
        raise ValueError("映射应为键值对象")
    if any(not role_ok(r) for r in [*by_id.values(),*by_style.values()]):
        raise ValueError("映射包含不支持的角色。自定义角色请使用 custom- 前缀")
    if set(by_id)-{str(i) for i in range(1,len(ps)+1)}:
        raise ValueError("映射段号超出范围或不是从 1 开始的十进制编号")
    names = [styles.name(p) or "" for p in ps]
    markers = [key(text(p)) for p in ps[:25]]
    if not protected and sum(any(t.startswith(label) for t in markers)
                             for label in ("课程名称","学生姓名","学号","任课教师","专业班级","指导教师","学生学号"))>=3:
        last = max(i for i,t in enumerate(markers,1) if t.startswith(
            ("课程名称","学生姓名","学号","任课教师","专业班级","指导教师","学生学号")))
        protected = next((i-1 for i,t in enumerate(markers,1) if i>last and
                          (t in TITLES or t in ("课程说明","报告正文","前言") or re.match(r"第.+章",t))),last)
        if protected<len(markers) and re.fullmatch(r"\d{4}年.*月制?",markers[protected]):
            protected += 1
    if set(by_style)-set(names):
        raise ValueError("映射中的样式名在正文顶层未出现，请先 inspect")
    def detect(p,name,t):
        s, k = key(name), key(t)
        level = styles.level(p)
        if re.match(r"^(toc|目录)\d+",s):
            return "toc"
        if k in TITLES:
            return TITLES[k]
        if k in BACK or re.match(r"^附录[A-Z一二三四五六七八九十]\s",t):
            return "back"
        if not t and not any(n.tag in (W+"drawing", W+"pict",W+"object",M+"oMath") for n in p.iter()):
            return "skip"
        if zone == "toc" and re.search(r"\d+$",t) and (re.search("[.…·]{2,}",t) or p.find(".//"+W+"tab") is not None):
            return "toc"
        if s in ("title","文档标题","标题","主标题"):
            return "title"
        if level and 1 <= level <= 9:
            return "h"+str(level)
        m = HEADING.fullmatch(s)
        if m and styles.outline(p) is None:
            return "h"+m[1]
        if len(t)<90 and not re.search(r"[。！？；]", t) and re.match(r"^(第\s*[一二三四五六七八九十百零〇两0-9]+\s*章|chapter\s+[0-9IVX]+\b)", t, re.I):
            return "h1"
        if zone=="ref" or s in ("bibliography","参考文献条目"):
            return "ref"
        if re.match(r"^(?:关键词|关键字|keywords?)[:：]",k):
            return "en-keywords" if k.startswith("key") else "zh-keywords"
        if re.fullmatch(r"第.+章[图表]",s):
            return "table" if s.endswith("表") else "figure"
        if re.match(r"^(续?表|"+TABLE_LABEL+r"\s+)[A-Z]?\s*\d+(?:[-.－]\d+)*(?:[.：:\s]|$)", t, re.I):
            return "table"
        if re.match(r"^(图|"+FIG_LABEL+r"\s+)[A-Z]?\s*\d+(?:[-.－]\d+)*(?:[.：:\s]|$)", t, re.I):
            return "figure"
        if re.match("^(数据来源|资料来源|source)[:：]",k):
            return "source"
        if p.find(".//"+M+"oMath") is not None:
            return "equation" if not t or p.find(".//"+M+"oMathPara") is not None or re.search(r"[（(]\d+(?:[-.]\d+)*[）)]$",t) else "inline"
        if any(n.tag in (W+"drawing",W+"pict",W+"object") for n in p.iter()):
            return "inline" if t else "image"
        if s.startswith(("code","代码","列表","list","toc","页眉","页脚","footnote","endnote")) or styles.list_info(p):
            return "skip"
        m = DECIMAL.match(t)
        if m and not UNIT.match(m[2]) and len(t)<75 and not re.search("[。！？；]",t):
            notices.append((i,"纯数字前缀也可能是版本号，候选 h"+str(m[1].count(".")+1)+"，请显式映射"))
            return "skip"
        if (len(t)<60 and re.match(r"^(?:[一二三四五六七八九十]+、|[（(][一二三四五六七八九十]+[)）]|\d{1,2}(?:\s+|[、.]\s+))",t)
                and not re.search("[。；！？]",t)):
            notices.append((i,"可能是标题或列表，请显式指定角色"))
            return "skip"
        if zone in ("zh","en"):
            return zone
        if zone in ("toc","appendix"):
            return "skip"
        return "body"

    zone = "main"
    rows, notices = [], []
    for i, (p,name) in enumerate(zip(ps,names),1):
        t = text(p)
        if styles.incomplete(p):
            notices.append((i,"样式继承链缺失或循环，跳过普通样式学习与写入"))
        role = by_id.get(str(i),by_style.get(name))
        if i<=protected and ("protect_through" in mapping or str(i) not in by_id):
            role = "skip"
        elif not role:
            role = detect(p,name,t)
        if role.endswith("-title") and role in TITLES.values():
            zone = role.split("-")[0]
        elif role == "back":
            zone = "ref" if key(t) in BIB else "appendix" if key(t).startswith(("附录","appendix")) else "main"
        elif role in ("zh-keywords","en-keywords","body") or re.fullmatch("h[1-9]",role):
            zone = "main"
        rows.append((i,p,role,name))
    # Protect likely cover matter before the first unambiguous heading.
    first = next((i for i,_,role,_ in rows if role in TITLES.values() or role=="h1"),None)
    if first and first > 1:
        for i,p,role,name in rows[:first-1]:
            if role=="body" and str(i) not in by_id and name not in by_style:
                rows[i-1] = (i,p,"skip",name)
                notices.append((i,"首个章节前的普通段落按前置页保护，如需处理请映射为 body"))
    return rows, notices
