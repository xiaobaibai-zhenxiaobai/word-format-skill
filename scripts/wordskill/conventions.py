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
