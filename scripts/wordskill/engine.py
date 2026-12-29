"""Operations are planned from one input, written to a new file, then reopened."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from . import attributes, coverage, layout, native, storage
from .package import W, MAIN, parse, guard, read_package, write_package, blockers, hazards, xml, sha
from .styles import Styles, STYLE_KEYS
from .roles import classify, role_ok, LOCKED
from .blocks import cell_rows
from .structure import profile_structure
from .report import record, write


def describe(parts,root,digest,mapping,cells,explain=False):
    styles = Styles(parts)
    rows,notes = classify(root,styles,mapping)
    all_rows = rows + cell_rows(root,styles,cells)
    info = storage.inspect(root,styles,all_rows,notes,digest)
    info.update(read_only=blockers(parts,root),objects=hazards(parts,root))
    info["structure"] = profile_structure(parts,root)
    coverage.extend_view(info,parts,root,styles,all_rows,explain)
    return info


def mapping_for(path,digest):
    m = storage.load_json(path) if path else {}
    if not isinstance(m,dict) or m.get("source_sha256",digest)!=digest:
        raise ValueError("映射文件不匹配此稿，请重新检查段号")
    return m


def scope(args,profile,digest=None):
    coverage.required(getattr(args,"require_coverage",None))
    only = set(args.only.split(",")) if args.only is not None else set()
    selected = set(args.roles.split(",")) if args.roles is not None else set()
    if only-STYLE_KEYS:
        raise ValueError("不支持的属性 "+",".join(sorted(only-STYLE_KEYS)))
    if only:
        blocked = [c for c in profile.get("conflicts",[]) if c["attribute"] in only
                   and (not selected or c["role"] in selected)
                   and c["attribute"] not in profile["roles"].get(c["role"],{})]
        if blocked and (selected or any(not any(c["attribute"] in props for props in profile["roles"].values())
                                        for c in blocked)):
            keys = ", ".join(c["role"]+"."+c["attribute"] for c in blocked[:8])
            raise ValueError("模板样本冲突 / Conflicting samples: "+keys+
                             "。请查 evidence.json → conflict_examples，用 learn --samples 选定样本或 revise --rules 确认规则。")
    if selected-profile["roles"].keys():
        raise ValueError("选定的角色没有对应规则")
    if (only or selected) and (args.layout or args.native or args.enable_native or args.all_checks):
        raise ValueError("精确范围模式不可同时运行页面或原生专项，请分两次处理")
    rules = {r:{k:v for k,v in d.items() if not only or k in only}
             for r,d in profile["roles"].items() if not selected or r in selected}
    rules = {r:v for r,v in rules.items() if v}
    if (only or selected) and not rules:
        raise ValueError("当前属性选择未匹配任何模板规则")
    missing = selected - rules.keys()
    if missing:
        raise ValueError("所选角色没有匹配的属性规则 "+",".join(sorted(missing)))
    for k in only:
        if not any(k in v for v in rules.values()):
            raise ValueError("模板中没有该属性 "+k)
    plan = {} if only or selected else deepcopy(profile["native"])
    bound = False
    additional = {}
    if args.native:
        additional = storage.load_json(args.native)
        if isinstance(additional,dict) and ("source_sha256" in additional or "modules" in additional):
            if not additional.get("source_sha256"):
                raise ValueError("含 modules 的计划缺少 source_sha256，请重新 inspect / "
                                 "Missing source_sha256. Use the native-plan.json from inspect.")
            if set(additional)!={"source_sha256","modules"} or not isinstance(additional["modules"],dict):
                raise ValueError("专项计划结构错误 / Expected only source_sha256 and a modules object.")
            if not digest or additional["source_sha256"]!=digest:
                raise ValueError("专项计划不匹配此稿 / Document changed. Run inspect again.")
            additional = additional["modules"]
            bound = True
        native.validate(additional)
        plan.update(additional)
    if args.require_bound_plan and (not bound or
            any(k not in additional for k in profile["native"])):
        raise ValueError("需要 inspect 生成的绑定计划 / Use native-plan.json with all configured modules.")
    if args.all_checks:
        for key in storage.NATIVE:
            plan.setdefault(key,{})
    native.validate(plan)
    if not bound and any("fixed_chapters" in options for options in plan.values()):
        raise ValueError("fixed_chapters 仅限绑定当前文档的计划 / Use a document-bound plan for fixed_chapters.")
    if args.enable_native and not any(o.get("apply") for o in plan.values()):
        raise ValueError("--enable-native 需要至少一个明确设置 apply 为 true 的原生专项")
    if args.layout and not profile["pages"]:
        raise ValueError("没有可用的页面规则")
    sections = plan.get("sections", {})
    if args.layout and args.enable_native and sections.get("apply"):
        layout.check_writers(profile["pages"], sections)
    tables = plan.get("tables",{})
    if args.enable_native and args.cells and tables.get("apply") and tables.get("mode")=="three_line":
        shared = {s.split(":")[0] for s in args.cells.split(",")} & {str(i) for i in tables.get("tables",[])}
        if any(r in ("custom-t"+i+"-head","custom-t"+i+"-body") and
               {"cell_borders","tab_stops"} & d.keys() for i in shared for r,d in rules.items()):
            raise ValueError("三线表与单元格边框或制表位同时写入，请分开处理并复核")
    return rules, plan, only, selected, bound


def style_check(styles,rows,rules,apply,*,exact_keys=False):
    results = []
    seen_cells = set()
    for i,p,role,name in rows:
        if role not in rules:
            continue
        loc = f"段 {i} · {role}" if isinstance(i,int) else i+" · "+role
        if any(n.tag in (W+"sdt", W+"txbxContent", W+"altChunk") for n in p.iter()):
            results.append(dict(record("styles","style.lock",loc,"待复核","复杂结构","常规段落","保持原样"), role=role))
            continue
        rule = rules[role]
        if rule.keys() & attributes.CELL.keys():
            tc = p.getparent()
            if tc in seen_cells:
                rule = {k:v for k,v in rule.items() if k not in attributes.CELL}
            seen_cells.add(tc)
        if role in ("body","zh","en") and styles.mixed_layout(p):
            from .stylevalues import RUN_KEYS
            layout_rules={k:v for k,v in rule.items() if k not in RUN_KEYS}
            if layout_rules:
                for row in styles.check(p,layout_rules,apply=False,exact_keys=exact_keys):
                    row.pop("repairable",None)
                    if row["status"]!="通过":
                        row.update(status="待复核",detail="字号差异较大，保留原段落布局。请核实行距、缩进和制表位。")
                    results.append(dict(row,module="styles",location=loc,role=role))
                rule={k:v for k,v in rule.items() if k in RUN_KEYS}
                if not rule:
                    continue
        for row in styles.check(p,rule,apply=apply,exact_keys=exact_keys):
            if row.pop("repairable",False):
                row["status"] = "不符合"
            results.append(dict(row,module="styles",location=loc,role=role))
    return results


def validate_result(parts,root,profile,opts,mapping,args):
    rules,plan,only,selected,_ = opts
    styles = Styles(parts)
    rows,notes = classify(root,styles,mapping)
    all_rows = rows + cell_rows(root,styles,args.cells)
    present = Counter(r for i,p,r,s in all_rows)
    # A boundary notice can point at the first editable paragraph. Show the
    # selected role instead of claiming the paragraph was left untouched.
    results = [record("mapping","uncertain",f"段 {i}","待复核",rows[i-1][2],"明确角色",msg)
               for i,msg in notes]
    if args.profile and not profile["roles"] and profile.get("review") and not only and not selected:
        results.append(record("scope","scope.no_samples","全文","未实测",0,"paragraph samples",
                              "模板无可用段落样本，请补充正文或确认映射。页面核对不代表正文样式已核验。"))
    checked = style_check(styles,all_rows,rules,False,exact_keys=bool(only))
    results.extend(checked)
    measured = {(x["role"],x["code"][6:]) for x in checked
                if "role" in x and x["status"]!="未适用"}
    for role in sorted(selected - present.keys()):
        results.append(record("scope","absent",role,"未实测","无对应段落","所选角色需存在"))
    for role in sorted(selected & present.keys()):
        for key in sorted(rules[role]):
            if (role,key) not in measured:
                results.append(record("scope","unmeasured."+key,role,"未实测","无可检测对象","所选角色需有适用属性"))
    if not selected:
        for key in sorted(only - {k for _,k in measured}):
            results.append(record("scope","unmeasured."+key,"样式","未实测","无可检测对象","所选属性需有适用段落"))
    if rules and not any(x["module"]=="styles" and x["status"]!="未适用" for x in results):
        results.append(record("scope","no-match","样式","未实测","没有匹配项","至少一条可检测规则"))
    for item in profile["conflicts"]:
        role,k = item["role"],item["attribute"]
        if (only and k not in only) or (selected and role not in selected):
            continue
        if role in present or role=="page":
            results.append(record("scope","conflict."+k,role,"待复核","模板样本不一致","明确规则","该项未强制套用，详见模板的 conflicts"))
    for role in profile["required"]:
        if not (only or selected) and not present[role]:
            results.append(record("scope","required",role,"不符合","缺失","模板指定必备角色"))
    if not (only or selected):
        results.extend(layout.check(root,profile["pages"],False,args.match_sections))
        if args.profile:
            for role in sorted(present.keys()-rules.keys()-LOCKED):
                results.append(record("scope","uncovered",role,"待复核",f"{present[role]} 段","指定适用规则","模板没有该角色的文字或段落参数"))
        from .review import review
        results.extend(review(parts,root,rows))
        if "captions" in plan or "equations" in plan:
            from .quality import references
            results.extend(references(root,rows))
        from .native.equations import tall_math
        for i,p,r,_ in rows:
            if r in ("equation","inline") and tall_math(p) and styles.sample(p).get("line_rule")=="exact":
                results.append(record("equations","equations.height",f"段 {i}","待复核","高公式与固定行距并存",
                                      "核实上下行间距","建议改为最小值并核对实际校样，防止公式压行"))
        for kind,n in hazards(parts,root).items():
            results.append(record("scope","object",kind,"待复核",n,"在目标环境核对","对象、链接或分页的显示效果不由段落属性保证"))
        if root.find(W+"body/"+W+"tbl") is not None and not args.cells and not plan.get("tables",{}).get("tables"):
            results.append(record("scope","no-table","表格","未实测","未选表格","用 --cells 或 tables 规则"))
        if not rules and not plan and not profile["pages"]:
            results.append(record("scope","empty","全文","未实测","无适用规则","需要模板或专项"))
    for reason in blockers(parts,root):
        results.append(record("scope","readonly","文档","待复核",reason,"仅只读检查"))
    if plan:
        old = xml(root)
        local = parts.copy()
        results.extend(native.run(local,root,rows,plan,apply=False))
        if old!=xml(root) or local!=parts:
            raise ValueError("专项在只读模式下尝试写入，已停止")
    return results,present


def process(args):
    src = args.source
    parts, root, digest = read_package(src)
    mapping = mapping_for(args.map,digest)
    profile = dict(roles={},pages={},required=[],conflicts=[],native={})
    rules_hash = ""
    if args.profile:
        profile,_,rules_hash = storage.load_bundle(args.profile)
        if profile.get("focus") and not (profile["roles"] or profile["pages"] or profile["native"]):
            raise ValueError("此模板仅有选区规则 / Use --focus with a bound focus-map.json")
    if not args.profile and not args.native and not args.all_checks:
        raise ValueError("请给出 --profile、--native 或 --all-checks")
    opts = scope(args,profile,digest)
    rules,plan,only,selected,bound = opts
    apply = args.command=="apply"
    # A map binds paragraph roles, never the positions in a separate plan.
    unbound_plan = not bound and (bool(args.native) or (apply and args.enable_native))
    if apply and (blockers(parts,root) or src.suffix.lower()!=".docx"):
        raise ValueError("仅对无签名、无保护、无未决修订的 DOCX 副本执行修改")
    if apply and not rules and not args.layout and not args.enable_native:
        raise ValueError("没有可写规则。原生专项需 --enable-native，页面修改需 --layout")
    with storage.fresh_dir(args.out) as folder:
        changes,extra = [],[]
        native_write = apply and args.enable_native
        if apply:
            old = parts.copy()
            styles = Styles(parts)
            rows,_ = classify(root,styles,mapping)
            cells = cell_rows(root,styles,args.cells)
            if args.layout:
                changes.extend(layout.check(root,profile["pages"],True,args.match_sections))
            if native_write:
                changes.extend(native.run(parts,root,rows,plan,apply=True))
                styles = Styles(parts)
                if args.cells:
                    last = max(int(entry.split(":")[0]) for entry in args.cells.split(","))
                    if any(c["code"]=="TBL.split" and c["status"]=="已修复" and c["table"]<=last
                           for c in changes):
                        raise ValueError("拆表会改变选定单元格的表号或范围，请先拆表，重新核对后再指定 --cells")
                    # Three-line layout replaces table nodes, even without a split.
                    cells = cell_rows(root,styles,args.cells)
                if plan.get("equations",{}).get("apply") and "equation" in rules:
                    from .native.equations import tall_math
                    eq = rules["equation"]
                    for i,p,role,_ in rows:
                        if role != "equation" or not tall_math(p):
                            continue
                        mode = eq.get("line_rule")
                        if not mode and "line_pt" in eq:
                            mode = "atLeast" if styles.sample(p).get("line_rule")=="atLeast" else "exact"
                        if mode == "exact":
                            raise ValueError(f"段 {i} 高公式与模板固定行距冲突，请确认最小行距或移除公式行距约束")
            changes.extend(style_check(styles,rows+cells,rules,True,exact_keys=bool(only)))
            table_plan = plan.get("tables",{})
            if (native_write and cells and table_plan.get("apply") and table_plan.get("mode")=="three_line"):
                # Cell styles must not silently invalidate a just-verified table.
                verified = {(c.get("table"),c["code"]) for c in changes
                            if c["module"]=="tables" and c["status"] in ("通过","已修复")}
                review_plan = native.recheck({"tables":table_plan},changes)
                for c in native.run(parts,root,rows,review_plan,apply=False):
                    if c["status"]=="待复核" and (c.get("table"),c["code"]) in verified:
                        raise ValueError(f'{c["location"]} 单元格样式与三线表规则冲突，核对 {c["code"]}')
            if native_write:
                original_order = {p:r for _,p,r,_ in rows}
                mapping = {"paragraphs":{str(i):original_order[p] for i,p in
                    enumerate(root.find(W+"body").findall(W+"p"),1) if p in original_order}}
            # A native switch for page/row settings alone grants no text edits.
            preserve_text = not any(o.get("apply") and k not in ("sections","tables")
                                    for k,o in plan.items()) and not (
                table_plan.get("apply") and table_plan.get("mode")=="three_line")
            guard(old,parts,parse(old[MAIN]),root,native_write,preserve_text=preserve_text)
            src = folder/"formatted.docx"
            expected_parts = dict(parts)
            expected_parts[MAIN] = xml(root)
            # A no-op must not change the identity of a document-bound plan.
            # ZIP timestamps and deflate settings differ across machines.
            comparable=old.copy()
            comparable[MAIN]=xml(parse(old[MAIN]))
            unchanged=expected_parts==old or expected_parts==comparable
            if unchanged:
                from shutil import copyfile
                copyfile(args.source,src)
                expected_parts=old
            else:
                write_package(src,parts,root)
            parts,root,out_digest = read_package(src)
            if unchanged and out_digest!=digest:
                raise ValueError("Unchanged DOCX copy failed the identity check.")
            if parts != expected_parts:
                raise ValueError("保存后的文档部件与已校验内容不一致，停止输出")
            if sha(args.source.read_bytes())!=digest:
                raise ValueError("运行期间原稿已变化，请重新处理")
            if native_write:
                storage.dump(folder/"result-map.json",dict(mapping,source_sha256=out_digest))
                opts = (rules,native.recheck(plan,changes),only,selected,bound)
                recheck = dict(source_sha256=out_digest,modules=opts[1]) if bound else opts[1]
                storage.dump(folder/"recheck-native.json",recheck)
                for c in changes:
                    if c["status"]=="待复核" and c["module"] in plan and plan[c["module"]].get("apply"):
                        extra.append(c)
        else:
            out_digest = digest
        results,present = validate_result(parts,root,profile,opts,mapping,args)
        for c in extra:
            if c not in results:
                results.append(c)
        if args.render:
            if not args.trusted:
                raise ValueError("仅对已确认可信的本地文档使用 --render --trusted")
            from .proof import render_word, scan_pdf
            pdf = folder/"proof.pdf"
            word_records = render_word(src,pdf)
            measured = {i for x in word_records if x["code"]=="WORD.reopen" and x["status"]=="通过"
                        for i in x.get("measured_tables", [])}
            results = [x for x in results if not (x["code"]=="TBL.span" and x["status"]=="未实测"
                                                   and x.get("table") in measured)]
            results.extend(x for x in word_records if not x["code"].startswith("QA.") or x not in results)
            out_pdf_hash = sha(pdf.read_bytes())
            if src.suffix.lower()!=".docx":
                results.extend(scan_pdf(pdf))
            if args.compare_pdf:
                from .proof import compare_pdf
                results.extend(compare_pdf(pdf,args.compare_pdf))
        elif args.compare_pdf:
            raise ValueError("比较需要 --render 或单独执行 compare")
        metadata = {"任务":args.command,"原稿 SHA-256":digest,"复查文件 SHA-256":out_digest,
                    "模板":(profile["name"]+" / "+profile["version"]+" / "+profile["kind"]) if args.profile else "专项独立运行",
                    "规则 SHA-256":rules_hash or "无模板","段落分布":dict(present),
                    "样式范围":args.only or "选定角色的可用属性","角色":args.roles or ", ".join(rules) or "无",
                    "原生专项":", ".join(plan) or "未选择","单元格":args.cells or "未单独指定",
                    "校样":"本机 Word 及 PDF" if args.render else "未实测，仅核对文档结构",
                    "跨环境":"已对比用户提供的第二份 PDF" if args.compare_pdf else "未对比"}
        if args.native:
            metadata["外部专项计划"] = "已核对文档摘要" if bound else "未绑定，请核对段号和表号"
        if args.render:
            metadata["校样 SHA-256"] = out_pdf_hash
        if args.compare_pdf:
            metadata["第二份校样 SHA-256"] = sha(args.compare_pdf.read_bytes())
        from .guidance import module_status
        modules=module_status(plan,native_write,changes,results)
        metadata["专项执行摘要"]=modules
        storage.dump(folder/"scope.json",dict(native=plan,module_status=modules,source_sha256=digest,
                                            bound_plan=bound,roles=list(rules),only=sorted(only),
                                            cells=args.cells,layout=args.layout,match_sections=args.match_sections))
        detail = coverage.summarize(profile,parts,root,opts,args,results)
        result = write(folder,metadata,results,changes,unbound_plan=unbound_plan,coverage=detail)
    return result
