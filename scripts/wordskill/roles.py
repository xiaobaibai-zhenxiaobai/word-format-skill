"""Paragraph roles. Only direct children of w:body are indexed."""
import re
from itertools import islice
from .package import W, M
from .conventions import (caption_sentence, REFERENCE_HEADINGS, TABLE_LABEL, FIG_LABEL, cover_label,
                          IDENTITY, CHAPTER, CHAPTER_PREFIX, QUANTITY)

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


_FORM = re.compile(r"课程说明|签字|签名|评阅意见|评语|评分表|填写要求|^signature\b|^evaluation\s+form\b",re.I)
_CHAPTER_TITLE = re.compile(r"^(第\s*[一二三四五六七八九十百零〇两0-9]+\s*章|chapter\s+[0-9IVX]+\b)",re.I)
_REPORT_FIELDS = (
    {"报告题目","报告标题","报告名称","reporttitle"},
    {"编制单位","编制部门","preparedby"},
    {"日期","编制日期","报告日期","date","reportdate"},
)


# Syntax, not the odd word 'class', 'return' or an inline mathematical '='.
_CODE = re.compile(
    r"^(?:(?:for|while|if|switch)\s*\([^)]{0,500}\)\s*(?:\{|.*;|$)|"
    r"(?:async\s+)?def\s+[A-Za-z_]\w*\s*\(.*\)\s*(?:->.+)?:\s*$|"
    r"(?:async\s+)?for\s+\w+\s+in\s+.+:\s*$|class\s+\w+(?:\([^)]*\))?\s*[:{]|"
    r"(?:public\s+|private\s+|static\s+|final\s+)*(?:const|let|var|int|long|float|double|bool|String|char|void)\s+"
    r"[*&]?\w+\s*(?:[=(].*[;{]|=[^=].+$)|"
    r"(?:#include\s*[<\"]|(?:print|printf|console\.log)\s*\(.*\)\s*;?$|"
    r"(?:from\s+[\w.]+\s+)?import\s+[\w.]+(?:\s+as\s+\w+)?;?$)|"
    r"\w+(?:\.\w+|\[[^]]+\])*\s*(?:[+\-*/]=|=(?!=))\s*[^;]+;\s*$|"
    r"(?:\w+::)?\w+\s*\(.*\);\s*$|[{}];?$)")


def _chapter_title(t):
    return len(t)<90 and not re.search(r"[。！？；]",t) and (_CHAPTER_TITLE.match(t) or CHAPTER_PREFIX.match(t))


def outline_candidates(ps, styles):
    """Suggest a numbered sequence, never silently convert lists into headings."""
    found = {}
    for i,p in enumerate(ps,1):
        t=text(p)
        match=re.fullmatch(r"([1-9]\d?(?:[.．]\d{1,2}){0,2})[.．]?\s+(.+)",t)
        if (not match or len(t)>65 or _FORM.search(t) or re.search("[。！？；!?;]",t)
                or styles.list_info(p) or UNIT.match(match[2]) or QUANTITY.match(match[2])
                or p.find(".//"+W+"tab") is not None or cover_label(t)
                or not re.search(r"[^\W\d_]",match[2])):
            continue
        found[i]=tuple(int(v) for v in re.split("[.．]",match[1]))
    # Consecutive children and a later chapter make a single numbered line
    # much less likely to be a score, date or an instruction in a form.
    for first,num in found.items():
        if num!=(1,):
            continue
        children=[i for i in range(first+1,min(len(ps)+1,first+36)) if i in found]
        if not children or found[children[0]]!=(1,1) or children[0]-first>6:
            continue
        later=next((i for i in children if len(found[i])==1),None)
        if not later or found[later]!=(2,) or not any(found[i]==(1,2) for i in children if i<later):
            continue
        if any(_FORM.search(text(p)) or cover_label(text(p)) for p in ps[first:later-1]):
            continue
        out={}
        last=()
        for i,keynum in found.items():
            if i<first:
                continue
            depth=len(keynum)
            if (keynum[:-1]==last[:depth-1] and
                    keynum[-1]==(last[depth-1]+1 if depth<=len(last) else 1)):
                out[str(i)]="h"+str(depth)
                last=keynum
        if str(later) in out:
            return out
    return {}


def _front_end(body, ps, styles, names, by_id, by_style):
    """Look for a cluster of fields first. Table cells never consume paragraph IDs."""
    def boundary(i,p,t):
        name = names[i-1]
        role = by_id.get(str(i),by_style.get(name))
        if role:
            return role=="h1" or role in TITLES.values()
        if not t or cover_label(t):
            return False
        if key(t) in TITLES or _chapter_title(t):
            return True
        if _FORM.search(t):
            return False
        match = HEADING.fullmatch(key(name))
        return (styles.level(p)==1
                or (match and match[1]=="1" and styles.outline(p) is None))

    labels = set()
    last = count = 0
    business_end = None
    report_fields = set()
    before_chapter = True
    form = False
    hint = None
    for block in body[:64]:
        if block.tag == W+"p":
            count += 1
            line = text(block)
            if boundary(count,block,line):
                if len(labels)>=2:
                    break
                # Cover titles may use Heading 1. A numbered chapter, abstract
                # or explicitly mapped heading is stronger evidence of body text.
                if (_chapter_title(line) or key(line) in TITLES or
                        by_id.get(str(count),by_style.get(names[count-1]))):
                    before_chapter = False
            candidates = [block]
        elif block.tag == W+"tbl":
            # A data table containing "Name" or "Student ID" after an
            # established numeric outline is not another cover. Keep the
            # boundary tentative, as for a lone numeric chapter.
            if len(labels)>=2 and last<count:
                if hint is None:
                    hint=outline_candidates(ps,styles)
                if hint:
                    start=int(next(iter(hint)))
                    if last<start<=count and not by_id.get(str(start)) and not by_style.get(names[start-1]):
                        return start-1,start
            candidates = islice(block.iter(W+"p"), 40)
        else:
            continue
        for p in candidates:
            t = text(p)
            form = form or bool(len(t)<75 and _FORM.search(t))
            label = cover_label(t)
            if label:
                labels.add(label)
                last = count
                if before_chapter and count<=10:
                    # Count distinct categories, not two synonyms for one field.
                    # A third category can extend a two-field cover.
                    for k,group in enumerate(_REPORT_FIELDS):
                        if label in group and k not in report_fields:
                            report_fields.add(k)
                            if len(report_fields)>=2:
                                business_end = count
        if count>=32:
            break
    if (len(labels)<(2 if form else 3) or
            not labels.intersection(IDENTITY | {"课程名称","指导教师","任课教师","指导老师"})):
        if business_end is not None:
            # An unsectioned business report still has body content. Stop at
            # the initial title/author/date block, not the end of the file.
            for i in range(business_end+1,len(ps)+1):
                t = text(ps[i-1])
                if t:
                    if boundary(i,ps[i-1],t):
                        return i-1, None
                    return business_end, i
            return business_end, business_end if len(report_fields)==2 else None
        return 0, None
    # A cover title can itself use Heading 1. Look beyond the fields. An
    # ambiguous first numbered line may extend protection, never activate SEQ.
    possible = None
    for i in range(last+1,len(ps)+1):
        p, name = ps[i-1], names[i-1]
        t = text(p)
        role = by_id.get(str(i), by_style.get(name))
        if boundary(i,p,t):
            return i-1, None
        if len(t)<75 and _FORM.search(t):
            possible = None
            continue
        m = CHAPTER.match(t)
        if (possible is None and m and m[2] and len(m[2])<=3 and int(m[2])==1 and len(t)<60 and
                t[m.end():] and not QUANTITY.match(t[m.end():]) and not styles.list_info(p)
                and not re.search(r"[。！？；!?;]",t) and not role):
            possible = i
    if possible:
        return possible-1, possible
    return len(ps), min(last+1,len(ps))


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
    uncertain = None
    if not protected and ps:
        protected, uncertain = _front_end(root.find(W+"body"), ps, styles, names, by_id, by_style)
    if set(by_style)-set(names):
        raise ValueError("映射中的样式名在正文顶层未出现，请先 inspect")
    def detect(p,name,t):
        s, k = key(name), key(t)
        level = styles.level(p)
        if re.match(r"^(toc|目录)\d+",s):
            return "toc"
        if k in TITLES:
            return TITLES[k]
        if zone == "toc" and re.search(r"\d+$",t) and (re.search("[.…·]{2,}",t) or p.find(".//"+W+"tab") is not None):
            return "toc"
        if (k in BACK or re.match(r"^附录[A-Z一二三四五六七八九十]\s",t)
                or (len(t)<=80 and not re.search(r"[。！？；!?;]",t) and
                    re.fullmatch(r"(?:附录\s*[A-ZＡ-Ｚ一二三四五六七八九十0-9]|(?i:appendix)\s+[A-Z0-9])(?:[\s:：.．、-]+.+)?",t))):
            return "back"
        if not t and not any(n.tag in (W+"drawing", W+"pict",W+"object",M+"oMath") for n in p.iter()):
            return "skip"
        if s in ("title","文档标题","标题","主标题"):
            return "title"
        if level and 1 <= level <= 9:
            return "h"+str(level)
        m = HEADING.fullmatch(s)
        if m and styles.outline(p) is None:
            return "h"+m[1]
        if _chapter_title(t):
            return "h1"
        if zone=="ref" or s in ("bibliography","参考文献条目"):
            return "ref"
        if re.match(r"^(?:关键词|关键字|keywords?)[:：]",k):
            return "en-keywords" if k.startswith("key") else "zh-keywords"
        if not s.startswith(("code","代码")) and _CODE.match(t):
            notices.append((i,"疑似代码段，保留文字、行距、缩进和制表位。确认后用映射指定角色。"))
            return "skip"
        if re.fullmatch(r"第.+章[图表]",s):
            return "table" if s.endswith("表") else "figure"
        if s not in ("caption","图题","表题","题注","figurecaption","tablecaption") and caption_sentence(t):
            if not any(n.tag in (W+"drawing",W+"pict",W+"object",M+"oMath") for n in p.iter()):
                return "body"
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
        if (len(t)<60 and re.match(r"^(?:[一二三四五六七八九十]+、|[（(][一二三四五六七八九十]+[)）]|\d{1,3}(?:\s+|[、.．](?=\s|[\u3400-\u9fff]|$)))",t)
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
    if uncertain:
        notices.append((uncertain,"前置页边界待确认，请映射首章为 h1 或指定 protect_through"))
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
