"""A machine-readable result and a portable, offline, searchable human report."""
from collections import Counter
from html import escape
from .storage import dump
from . import __version__, report_en

MODULES = dict(styles="段落与文字", page="页面设置", scope="覆盖范围", mapping="角色识别", review="对象与链接",
               numbering="标题编号", sections="分节页码", captions="图表题注", equations="数学公式",
               tables="表格", bibliography="参考文献", compatibility="跨环境比较", fill="槽位填充")
MODULES["visual-qa"] = "页面校样"
ORDER = ("不符合","待复核","未实测","已修复","通过","未适用")


def record(module,code,location,status,actual="",expected="",detail=""):
    return dict(module=module,code=code,location=location,status=status,actual=actual,expected=expected,detail=detail)


def status_of(items):
    counts = Counter(x["status"] for x in items)
    if counts["不符合"]:
        return "未通过"
    if counts["待复核"] or counts.keys()-set(ORDER):
        return "需复核"
    if counts["未实测"] or not counts["通过"]:
        return "证据不足"
    return "范围内通过"


PARTIAL_PASS = "范围内通过（部分属性未核验）"
LEGACY_PASS = "范围内通过（旧模板缺少属性清单）"
PASS_VERDICTS = frozenset({"范围内通过", PARTIAL_PASS, LEGACY_PASS})

WARNINGS = {
    "coverage.legacy":"旧模板没有属性清单，仅核对已记录规则。请用原模板重新学习到新版本目录。",
    "mapping.uncertain":"段落角色或前置页边界待确认，请核对映射。",
    "coverage.partial":"部分模板属性缺少核验证据，请查看属性覆盖范围。",
    "plan.unbound":"未绑定的专项计划，请核对段落和表格位置。",
}


def write(folder,meta,items,changes=(),*,unbound_plan=False,coverage=None):
    items = [{k:v for k,v in row.items() if k!="anchor"} for row in items]
    changes = [{k:v for k,v in row.items() if k!="anchor"} for row in changes]
    changes = [c for c in (*changes,*items) if c["status"]=="已修复"]
    items = [c for c in items if c["status"]!="已修复"]
    verdict = status_of(items)
    counts = Counter(x["status"] for x in items)
    result = dict(version=__version__,verdict=verdict,summary=dict(counts),change_count=len(changes),
                  meta=meta,checks=items,changes=changes)
    if coverage is not None:
        result["coverage"] = coverage
        dump(folder/"coverage.json",coverage)
    codes = []
    if any(x["module"]=="mapping" and x["code"]=="uncertain" for x in items):
        codes.append("mapping.uncertain")
    if unbound_plan:
        codes.append("plan.unbound")
    if coverage and coverage["unverified"]:
        codes.append("coverage.partial")
    if coverage and coverage["template_inventory"]=="unavailable":
        codes.append("coverage.legacy")
    if verdict=="范围内通过":
        if "coverage.legacy" in codes:
            result["verdict"] = LEGACY_PASS
        elif "coverage.partial" in codes:
            result["verdict"] = PARTIAL_PASS
    translated=report_en.english(result)
    if codes:
        for data,messages in ((result,WARNINGS),(translated,report_en.WARNINGS)):
            data["warning_codes"] = codes
            data["warning"] = " ".join(messages[k] for k in codes)
    dump(folder/"report.json",result)
    dump(folder/"report.en.json",translated)
    def summary(data):
        return {k:data[k] for k in ("verdict","summary","change_count")}
    # Never include free text, source hashes, metadata, paths or row values.
    safe={"version":__version__}
    if codes:
        safe["warning_codes"] = codes
    for lang,data,allowed in (("zh",result,ORDER),("en",translated,report_en.STATUS.values())):
        safe[lang]=dict(summary(data),summary={k:v for k,v in data["summary"].items() if k in allowed})
    dump(folder/"summary.json",safe)
    render(folder/"report.html",result,False)
    render(folder/"report.en.html",translated,True)
    output = summary(result)
    if codes:
        output["warning_codes"] = codes
        output["warning"] = result["warning"]+" "+translated["warning"]
    return output


def coverage_panel(info,en):
    if not info:
        return ""
    title = "Property coverage" if en else "属性覆盖范围"
    labels = {"measured":("已比对", "Compared"), "unverified":("未完整核验","Unverified or partial"),
              "excluded":("范围外","Excluded"), "conflicts":("样本冲突","Conflicts"),
              "missing_required":("必查项缺证据","Missing required evidence"),
              "target_detected":("稿件中的提示项","Signals in the checked document")}
    note = ("One key can have different outcomes by role. Discovery is limited to known signals. "
            "See coverage.json for the catalog and role breakdown." if en else
            "同一属性在不同角色上可能只核验了一部分。仅识别已登记的标记。属性清单和角色明细见 coverage.json。")
    if info["template_inventory"]=="unavailable":
        note += (" No template inventory. Learn again for full diagnostics." if en else
                 " 本次没有模板属性清单，旧模板可重新学习补充诊断。")
    names_zh = dict(paragraph_shading="段落底纹", paragraph_borders="段落边框", tab_stops="制表位",
                    cell_shading="单元格底纹", cell_borders="单元格边框", cell_vertical_align="单元格垂直对齐",
                    auto_space_de="中西文间距", auto_space_dn="中文与数字间距", snap_to_grid="对齐网格",
                    kinsoku="行首行尾禁则", overflow_punct="标点溢出", top_line_punct="行首标点压缩",
                    word_wrap="西文单词换行", adjust_right_ind="右缩进调整", mirror_margins="镜像页边距",
                    doc_grid="文档网格", highlight="突出显示", strike="删除线", double_strike="双删除线",
                    hidden="隐藏文字", table_style="表格样式", vertical_position="上下标", run_shading="字符底纹")
    def label(key):
        return key if en or key not in names_zh else names_zh[key]+" ("+key+")"
    names_zh.update(strike_mode="删除线模式", script_mode="上下标", caps_mode="大小写显示",
                    text_shading="文字底纹", underline_color="下划线颜色",
                    allow_break_across_pages="允许跨页断行",header_rows="重复表头行数")
    for prefix,owner in (("table","表级"),("cell","格级")):
        for k,side in zip(("top","bottom","left","right"),"上下左右"):
            names_zh[f"{prefix}_padding_{k}_pt"] = owner+side+"内边距"
    rows = "".join("<dt>"+names[int(en)]+"</dt><dd>"+escape(", ".join(map(label,info[k])) or "—")+"</dd>"
                   for k,names in labels.items())
    return f"<h2>{title}</h2><dl>{rows}</dl><p>{note}</p>"


def render(path,result,en):
    def esc(v):
        return escape(("Not set" if en else "未设置") if v is None else str(v),quote=True)
    modules=report_en.MODULES if en else MODULES
    order=tuple(report_en.STATUS[k] for k in ORDER) if en else ORDER
    def html_row(x):
        cells=[x["status"],modules.get(x["module"],x["module"]),x.get("location"),
               x.get("code"),x.get("actual",""),x.get("expected",""),x.get("detail","")]
        return '<tr data-s="'+esc(x["status"])+'">'+''.join("<td>"+esc(v)+"</td>" for v in cells)+"</tr>"
    data=sorted(result["checks"]+result["changes"],key=lambda x:order.index(x["status"]) if x["status"] in order else 0)
    totals=Counter(x["status"] for x in data)
    buttons=''.join(f'<button type="button" data-filter="{esc(k)}">{esc(k)} <strong>{totals[k]}</strong></button>'
                    for k in order if totals[k])
    heading="Native module summary" if en else "专项执行摘要"
    info=result["meta"].get(heading,{})
    panel=""
    if any(item["mode"]!="not_selected" for item in info.values()):
        titles=(("Module","Mode","Changes","Passed","Unresolved","N/A") if en else
                ("专项","调用方式","修改","通过","需处理","未适用"))
        modes={"write_requested":("请求写入","Write requested"),"check_only":("只检查","Check only"),
               "not_selected":("未选择","Not selected")}
        headers="".join("<th>"+label+"</th>" for label in titles)
        rows=[]
        for name,item in info.items():
            cells=[modules.get(name,name),modes[item["mode"]][int(en)],
                   *(item[k] for k in ("changes","passed","unresolved","not_applicable"))]
            rows.append("<tr>"+"".join("<td>"+esc(v)+"</td>" for v in cells)+"</tr>")
        panel=(f"<h2>{heading}</h2><section><table><thead><tr>{headers}</tr></thead>"
               +"<tbody>"+"".join(rows)+"</tbody></table></section>")
    metadata=''.join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k,v in result["meta"].items() if k!=heading)
    messages = report_en.WARNINGS if en else WARNINGS
    warnings = "".join(f'<p><strong>{esc(k)}</strong> · {esc(messages[k])}</p>'
                       for k in result.get("warning_codes",()))
    if (result["meta"].get("Task" if en else "任务")=="finish" and
            result["verdict"]!=(report_en.VERDICT["范围内通过"] if en else "范围内通过")):
        draft=("DRAFT · Resolve the outstanding checks before distribution." if en else
               "仅供复核 · 存在未通过或未核实的项目，请勿作为终稿交付。")
        warnings='<p><strong>'+draft+'</strong></p>'+warnings
    if warnings:
        info = result.get("coverage",{})
        keys = info.get("unverified",[])
        if keys:
            label = "Unverified or partial" if en else "未完整核验的属性"
            warnings += f'<p>{label} · {esc(", ".join(keys))}</p>'
        warnings = '<aside role="alert">'+warnings+'</aside>'
    if en:
        lang,title,other,label="en","Word formatting review","report.html","中文"
        cols=("Result","Module","Location","Check","Observed","Expected","Notes")
        all_rows,search="All","Search locations, properties or modules"
        note=("The verdict covers only the selected rules and proofs. Changes are logged separately from the final checks. "
              "Manual review is needed for pagination, graphics and printing without a proof from the target application. "
              "Source text and some technical values retain their original language. Keep the full report private.")
    else:
        lang,title,other,label="zh-CN","Word 格式验收","report.en.html","English"
        cols=("结果","模块","位置","项目","检测值","目标值","说明")
        all_rows,search="全部","搜索段号、属性或专项"
        note="结论仅覆盖本次选择的规则与校样。已修复为操作记录，最终判断以复查项为准。缺少目标软件的实际校样时，分页、图形和打印效果仍需核验。完整报告可能含原文，请妥善保管。"
    html=f"""<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{title}</title>""" + """<style>
    *{box-sizing:border-box}body{margin:auto;padding:3vw 4vw 6vw;color:#18334a;background:#f4f7fa;font:15px/1.6 system-ui,'Microsoft YaHei',sans-serif}
    header{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px;border-bottom:2px solid #174964}
    h1{margin:0;font-size:28px}header b{font-size:22px;color:#005f62}
    dl{display:grid;grid-template-columns:max-content auto;gap:4px 24px;overflow-wrap:anywhere}
    aside{border-left:5px solid #ac5700;background:#fff3db;padding:10px 16px;margin:12px 0;overflow-wrap:anywhere}
    aside p{color:#713c04;margin:4px 0}header:has(+aside) b{color:#874300}
    dt{color:#566676}dd{margin:0}p{color:#506477}
    nav{display:flex;gap:6px;flex-wrap:wrap;margin:20px 0 10px}input,button{font:inherit;padding:6px 12px;border:1px solid #becfdc;background:white;border-radius:6px}
    input{flex:1;min-width:154px}button{cursor:pointer;color:#18334a}button.active{background:#154b66;color:white}
    section{overflow:auto;background:white;border-radius:8px}table{border-collapse:collapse;width:100%;font-size:14px}
    td,th{padding:11px 12px;text-align:left;border-bottom:1px solid #e0e9ef;overflow-wrap:anywhere;min-width:92px;max-width:380px}
    th{background:#183d54;color:white}td:first-child{font-weight:bold;color:#065f5b}td:last-child{min-width:180px}
    [data-s="不符合"] td:first-child,[data-s="Mismatch"] td:first-child{color:#aa2535}[data-s="待复核"] td:first-child,[data-s="Manual review"] td:first-child{color:#965708}[data-s="未实测"] td:first-child,[data-s="Not tested"] td:first-child{color:#555}
    @media print{nav{display:none}body{padding:0}section{overflow:visible}th{color:black}td,th{min-width:0!important;font-size:9pt}tr{break-inside:avoid}}
    a{color:#005f62}td{unicode-bidi:isolate} @media(max-width:640px){dl{grid-template-columns:1fr;gap:0}dd{margin-bottom:8px}}
    </style>""" + f"""
    <header><h1>{title}</h1><b>{esc(result["verdict"])}</b><a href="{other}">{label}</a></header>
    {warnings}<dl>{metadata}</dl><p>{note}</p>
    {panel}
    {coverage_panel(result.get("coverage"),en)}
    <nav><button type="button" class="active" data-filter="">{all_rows}</button>{buttons}
    <input type="search" placeholder="{search}" aria-label="{search}"></nav>
    <section><table><thead><tr>{''.join('<th>'+v+'</th>' for v in cols)}</tr></thead>
    <tbody>{''.join(map(html_row,data))}</tbody></table></section>""" + """
    <script>
    const buttons=document.querySelectorAll('button'), input=document.querySelector('input'), rows=document.querySelectorAll('tbody tr[data-s]')
    let tag=''
    function filter(){const query=input.value.trim().toLowerCase()
    for(const r of rows)r.hidden=(tag!==''&&tag!==r.dataset.s)||!r.textContent.toLowerCase().includes(query)}
    for(const b of buttons)b.onclick=()=>{for(const a of buttons)a.classList.toggle('active',a===b)
    tag=b.dataset.filter;filter()}
    input.oninput=filter
    </script></html>"""
    path.write_text(html,encoding="utf-8")
