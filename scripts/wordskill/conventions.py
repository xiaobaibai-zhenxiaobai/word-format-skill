"""Shared, finite labels for paragraph classification and native checks."""
import re

CHAPTER_LABELS = {"en":"Chapter","de":"Kapitel","fr":"Chapitre","es":"Capítulo","it":"Capitolo"}
CHAPTER_PREFIX = re.compile(
    r"^\s*("+"|".join(CHAPTER_LABELS.values())+r")\s+([1-9][0-9]{0,2})([:.]?)(?:\s+|$)",re.I)
REFERENCE_HEADINGS = {"参考文献","主要参考文献","参考资料","references","bibliography","workscited",
                      "literaturverzeichnis","bibliographie","références","referencias","bibliografia","bibliografía"}
TABLE_LABEL = r"(?:tableau|tabelle|table|tabla|tabella)"
CONTINUED = {"table":"continued","tabelle":"Fortsetzung","tableau":"suite","tabla":"continuación","tabella":"continua"}


def continuation(text):
    if text.startswith("续表"):return True
    m=re.match(r"^("+TABLE_LABEL+r")\s+[A-Z]?\d+(?:[.\-－]\d+)*\s*\(([^()]+)\)",text,re.I)
    return bool(m and m[2].casefold()==CONTINUED[m[1].casefold()].casefold())

FIG_LABEL = r"(?:fig(?:ure|ura)?\.?|abbildung|abb\.)"


# Parse ambiguous groups on visible text, before matching individual editable
# runs. A normal hyphen inside 1-2 remains a chapter/sequence separator.
EQUATION_LABEL = (r"(?:公式|(?<![方形模格样仪款制范正])式|"
                  r"\b(?:eq\.?|equation|gleichung|gl\.|équation|ecuación|equazione))")
_GROUP_LABEL = re.compile(
    r"(?P<Table>表|\b(?:"+TABLE_LABEL+r"|tables|tabellen|tableaux|tablas)(?=\s))"
    r"|(?P<Fig>图|\b(?:"+FIG_LABEL+r"|figs?\.?|figures|figuras|abbildungen)(?=\s))"
    r"|(?P<Eq>"+EQUATION_LABEL+r"|\b(?:eqs\.?|equations|gleichungen|équations|ecuaciones|equazioni))(?=\s*[（(])",
    re.I)
_GROUP_NUMBER = r"(?P<n>\d{1,12}(?:\s*[-.．－]\s*\d{1,12})?)(?![0-9a-zA-Z_])"
_ITEM = re.compile(r"\s*"+_GROUP_NUMBER)
_FORMULA = re.compile(r"\s*[（(]\s*"+_GROUP_NUMBER+r"\s*[）)]")
_GROUP_JOIN = re.compile(
    r"\s*(?:(?P<range>[-－–—−～~〜/／]|至|到|\b(?:to|through|bis|au)\b)"
    r"|[、,，]|及|与|和|\b(?:and|or|und|et|y|a|e)\b)\s*",re.I)


def grouped_mentions(text):
    """Yield kind, label position and both number spans, including shorthand."""
    for label in _GROUP_LABEL.finditer(text):
        kind=label.lastgroup
        item=_FORMULA if kind=='Eq' else _ITEM
        first=item.match(text,label.end())
        if not first:
            continue
        join=_GROUP_JOIN.match(text,first.end())
        if not join:
            # The plural is explicit in "Tables 1-3". The same digits in
            # singular "Table 1-3" are a supported, ordinary chapter label.
            if kind!='Eq' and label[0].casefold().rstrip('.').endswith(('s','en','aux')):
                pair=re.fullmatch(r"(\d+)\s*[-－]\s*(\d+)",first['n'])
                if pair:
                    a=first.start('n')
                    yield kind,label.start(),(a,a+pair.end(1)),(a+pair.start(2),first.end('n'))
            continue
        repeat=_GROUP_LABEL.match(text,join.end())
        if repeat and (not join['range'] or repeat.lastgroup!=kind):
            # "Table 1 and Table 2" has two fully qualified mentions.
            continue
        second=item.match(text,repeat.end() if repeat else join.end())
        if second:
            yield kind,label.start(),first.span('n'),second.span('n')


# Keep an explicit Caption style or mapping authoritative. In ordinary prose a
# number may begin the sentence instead of describing an adjacent object.
_LEAD = re.compile(r"^(?:图|表|(?:"+TABLE_LABEL+"|"+FIG_LABEL+r")\s+)\s*"
                   r"[0-9]+(?:[-.－．][0-9]+)*\s*(?P<tail>.*)$",re.I)
_PREDICATE = re.compile(
    r"^(?:为(?!期|数)|是|给出|提供了|示出|所示|所列|列出|列示|汇总了|描述了|记录了|展示|反映|"
    r"说明了|可见|表明|中(?:的|所|有|可以|给出)|揭示|显示(?:了|出|，|的|$)|对比了|分别|将|可以|"
    r"(?:shows?|lists?|is|are|compares?|presents?|depicts?|illustrates?|describes?|"
    r"summari[sz]es?|reports?|provides?|contains?|gives?|zeigt|enthält|stellt|"
    r"présente|montre|illustre|muestra|indica|mostra|riporta)\b)",re.I)


def caption_sentence(text):
    m=_LEAD.match(text)
    if not m:
        return False
    if any(start==0 for _,start,_,_ in grouped_mentions(text)):
        return True
    tail=m["tail"]
    if not tail or tail.startswith((':','：','、')):
        return False
    if re.fullmatch(r"(?:世纪|年|月|日|天|次|台|份|套|项|件|家|种|人|个|笔|米|元|克|吨|kg|g|km|mm|cm|ml|gb|mb|kb|h|s)",tail.strip(),re.I):
        return True
    return bool(_PREDICATE.match(tail) or re.search(r"[。；！？!?]$",tail)
                or re.match(r"^(?:[%％‰°℃]|公里|千米|毫米|厘米|公斤|千克|万元|亿元|个月|个|月份)",tail)
                or (tail.endswith(".") and len(tail.split())>=4))


# A numeric token is not proof of heading level. Native consumers additionally
# require an h1. With a final dot accept whitespace or adjoining CJK text only.
CHAPTER = re.compile(
    r"^\s*(?:第\s*([0-9一二三四五六七八九十百零〇两]+)\s*章|"
    r"(\d+)(?:[.．](?=\s|[\u3400-\u9fff])(?!\s*\d)|(?=\s)))\s*")

# Only return a fixed label, never the value. Bare English nouns such as
# 'Class' must not match ordinary prose beginning with 'Classical'.
_FIELD = re.compile(
    r"^(报告题目|报告标题|报告名称|编制单位|编制部门|编制日期|报告日期|ReportTitle|PreparedBy|ReportDate|"
    r"学生姓名|学生学号|姓名|学号|年级|专业班级|专业|班级|指导教师|任课教师|学院|分院|院系|"
    r"课程名称|课程名|指导老师|提交日期|日期|学校|学生|StudentName|StudentID|Name|Grade|Class|"
    r"Department|Instructor|Supervisor|Course|Date|Major|Faculty)(?=[:：_＿]|$)",re.I)
_FILLED = re.compile(
    r"^(学生姓名|学生学号|姓名|学号|年级|专业班级|指导教师|任课教师|学院|分院|院系|课程名称|指导老师|"
    r"(?:编制日期|报告日期|日期|ReportDate|Date)(?=\d)|提交日期|StudentID|StudentName|Instructor|Supervisor|Department|Grade|Class)"
    r"(?=[\w·-])",re.I)
IDENTITY = frozenset(("学号","学生学号","学生姓名","studentid","studentname"))


def cover_label(line):
    value = "".join(line.split())
    if not value or len(value)>75:
        return None
    hit = _FIELD.match(value)
    if hit:
        return hit[1].casefold()
    hit = _FILLED.match(value)
    if not hit or re.search(r"[。！？；!?;]|[.]$",value):
        return None
    label, tail = hit[1].casefold(), value[hit.end():]
    if label.isascii() and not (tail[0].isupper() or tail[0].isdigit() or
                                not tail[0].isascii() or label in ("studentid","studentname")):
        return None
    return label
# A leading number in a title can be data, including quantities with a space.
QUANTITY = re.compile(
    r"^(?:[%‰°$€£¥]|[亿万千百]*[美港日欧]?元|人民币|年(?:度)?(?:累计|增长|总额)|月份|个百分点|公斤|千克|"
    r"(?:million[s]?|billion[s]?|trillion[s]?|thousand[s]?|percent|per cent|milliarden?|millionen|prozent|"
    r"usd|eur|gbp|sgd|rmb|cny|dollars?|euros?|kg|km|cm|mm|mg|ml|m|g|gb|mb|hz|kw|hours?|years?|days?)\b)",re.I)
