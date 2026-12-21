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
# A leading number in a title can be data, including quantities with a space.
QUANTITY = re.compile(
    r"^(?:[%‰°$€£¥]|[亿万千百]*[美港日欧]?元|人民币|年(?:度)?(?:累计|增长|总额)|月份|个百分点|公斤|千克|"
    r"(?:million[s]?|billion[s]?|trillion[s]?|thousand[s]?|percent|per cent|milliarden?|millionen|prozent|"
    r"usd|eur|gbp|sgd|rmb|cny|dollars?|euros?|kg|km|cm|mm|mg|ml|m|g|gb|mb|hz|kw|hours?|years?|days?)\b)",re.I)
