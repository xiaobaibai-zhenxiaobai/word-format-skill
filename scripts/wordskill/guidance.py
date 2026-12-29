"""Text-free recommendations. Never infer permission to change the file."""
from .roles import outline_candidates, text
from .storage import NATIVE

# A module count is inventory, never authorization or a validation result.
_INSTRUCTIONS={
    "numbering":("确认标题层级、章号模式和语言后再转换。","Confirm heading levels, mode and language."),
    "sections":("逐节确认页边距、分节位置和页眉页脚。","Review section boundaries, margins and headers/footers."),
    "captions":("核实真题注、正文旧号和重号的目标段。","Confirm caption roles, source numbers and duplicate targets."),
    "equations":("核实独立公式、原编号和正文引用。","Review display equations, labels and references."),
    "tables":("确认表号、表头行数和分页位置，嵌套表需人工核对。","Select table IDs and headers. Review page breaks and nested tables."),
    "bibliography":("定位书目和引文。混合段请用 spans 限定范围。","Confirm entries and citations. Use spans for mixed paragraphs.")
}


def module_status(plan,enabled,changes,checks):
    """Keep an explicit request distinct from an actual write and its result."""
    result={}
    for key in NATIVE:
        mode=("not_selected" if key not in plan else
              "write_requested" if enabled and plan[key].get("apply") else "check_only")
        count=sum(r["module"]==key and r["status"]=="已修复" for r in changes)
        selected=[r for r in checks if r["module"]==key] if key in plan else []
        result[key]=dict(mode=mode,changes=count,
                         passed=sum(r["status"]=="通过" for r in selected),
                         unresolved=sum(r["status"] in ("待复核","未实测","不符合") for r in selected),
                         not_applicable=sum(r["status"]=="未适用" for r in selected))
    return result


def prepare(view,rows,styles,suggest=True):
    """Use only top-level paragraphs for samples. Cell ids belong to a different scope."""
    digest=view["source_sha256"]
    body=[i for (i,p,r,_),item in zip(rows,view["paragraphs"])
          if r=="body" and text(p) and item["properties"] and not styles.mixed_layout(p)
          and not styles.incomplete(p)]
    hints=outline_candidates([p for _,p,_,_ in rows],styles) if suggest else {}
    advice=None
    suggestion=None
    if hints and any(rows[int(i)-1][2]=="skip" for i in hints):
        first=min(int(i) for i in hints)
        prefix=first-1 if all(r=="skip" for _,_,r,_ in rows[:first-1]) else 0
        suggestion=dict(source_sha256=digest,paragraphs=hints,styles={})
        if prefix:
            suggestion["protect_through"]=prefix
        advice=dict(file="suggested-map.json",first=first,headings=len(hints),
                    protect_through=prefix,requires_confirmation=True)
    headings={"h"+str(n) for n in range(1,10)}
    counts=dict(numbering=sum(r in headings for _,_,r,_ in rows),
                sections=len(view["sections"]),tables=len(view["tables"]),
                captions=sum(r in ("figure","table") for _,_,r,_ in rows),
                equations=sum(r=="equation" for _,_,r,_ in rows),
                bibliography=sum(r=="ref" for _,_,r,_ in rows))
    warnings=[]
    if not body:
        warnings.append("body_sample_missing")
    if view["review"]:
        warnings.append("mapping_review")
    if any(t["nested"] or t["vertical_merge"] for t in view["structure"]["tables"]):
        warnings.append("complex_tables")
    if view["read_only"]:
        warnings.append("read_only")
    return dict(source_sha256=digest,body_samples=body,warnings=warnings,
                review_ids=sorted({r["id"] for r in view["review"]}),
                suggestion=advice,
                zh="先确认映射、前置页与代表段。无正文样本时请提供范例或独立规则，避免学习表单。",
                en="Review mappings, front matter and sample IDs. Supply a body example or explicit rules if missing.",
                native={k:dict(enabled=False,objects=counts[k],zh=_INSTRUCTIONS[k][0],en=_INSTRUCTIONS[k][1])
                        for k in NATIVE}),suggestion
