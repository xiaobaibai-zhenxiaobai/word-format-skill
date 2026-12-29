#!/usr/bin/env python3
"""One entry point for an offline Word-format skill."""
import argparse
from copy import deepcopy
from pathlib import Path
import json
import sys
import importlib
import platform
import shutil
import os


def environment(uno_python=None):
    """Check real imports, including native extensions, without launching office applications."""
    packages = {}
    for module in ("lxml.etree","docx","PIL.Image","numpy","pypdfium2","latex2mathml.converter"):
        try:
            importlib.import_module(module)
            packages[module] = True
        except (ImportError,OSError,RuntimeError):
            packages[module] = False
    core = sys.version_info >= (3,11) and packages["lxml.etree"]
    sheet = False
    math_component = "not_checked"
    if core:
        from wordskill.mathinput import _stylesheet, libreoffice_math
        math_component = libreoffice_math()
        try:
            sheet = _stylesheet().is_file()
        except (OSError,ValueError,RuntimeError):
            pass
    registered = False
    if sys.platform=="win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT,r"Word.Application\CLSID"):
                registered=True
        except OSError:
            pass
    powershell = (sys.platform=="win32" and bool(os.environ.get("SystemRoot")) and
                  (Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe").is_file())
    from wordskill.uno_probe import locate
    bridge,_,_=locate(uno_python)
    return dict(uno_bridge=bridge,platform=platform.system(),python=platform.python_version(),packages=packages,
                core=core,examples=core and packages["docx"],math_portable=core,office_xsl=sheet,
                libreoffice_math=math_component,
                linux_writer_on_path=sys.platform.startswith("linux") and bool(shutil.which("soffice") or shutil.which("libreoffice")),
                pdf=core and all(packages[k] for k in ("PIL.Image","numpy","pypdfium2")),
                word_registered=registered,windows_powershell=powershell,
                hints=["Use a virtual environment and requirements-full.txt for examples and PDF checks.",
                       "LibreOffice may omit equations without Math. Verify the exported PDF with examples/math_probe.py.",
                       "Linux: --check-env --uno-python /absolute/path/to/python tests the UNO import. The document renderer is tested separately.",
                       "Use --math-engine portable for basic MathML. Word rendering requires desktop Word on Windows."])


if __name__=="__main__" and sys.argv[1:2]==["--check-env"]:
    probe=argparse.ArgumentParser(prog="main.py --check-env",allow_abbrev=False)
    probe.add_argument("--uno-python",type=Path,help="Explicit, trusted Linux Python with UNO")
    requested=probe.parse_args(sys.argv[2:]).uno_python
    info=environment(requested)
    print(json.dumps(info,indent=2))
    sys.exit(0 if info["core"] and (not requested or info["uno_bridge"]=="available") else 1)

from lxml import etree as ET

from wordskill import __version__, storage, engine, report, proof
from wordskill.package import read_package, write_package, guard, blockers, sha, M, parse, MAIN, xml
from wordskill.blocks import fill, story_index


class CommandParser(argparse.ArgumentParser):
    batch=False

    def parse_args(self,*args,**kwargs):
        parsed=super().parse_args(*args,**kwargs)
        if getattr(parsed,"check_env",False):
            self.error("--check-env must be used alone")
        return parsed

    def error(self,message):
        if self.batch:
            self.exit(2,json.dumps(dict(error="usage",message=message))+"\n")
        super().error(message)


def parser(batch=False):
    cli = CommandParser(allow_abbrev=False,description="学习、保存、复用和验证本地 Word 模板")
    cli.add_argument("--version",action="version",version=__version__)
    cli.add_argument("--check-env",action="store_true",help="检查 Python、PDF、Office，可加 --uno-python 绝对路径测试 UNO")
    cli.add_argument("--batch",action="store_true",help="命令前指定。JSON 诊断，严格检查未通过返回 3")
    commands = cli.add_subparsers(dest="command",required=True)

    def sub(name,label,source=True,out=True,strict=False):
        p = commands.add_parser(name,help=label,description=label)
        if source:
            p.add_argument("source",type=Path)
        if out:
            p.add_argument("--out",required=True,type=Path,help="全新目录，不覆盖已有内容")
        if strict:
            p.add_argument("--strict",action="store_true",help="非范围内通过则返回退出码 2")
        return p

    sub("capabilities","列出样式、页面、只读与提示项 / Property catalog",source=False,out=False)

    p=sub("finish","独立检查目录、插图与来源 / Delivery checks and opt-in repairs",strict=True)
    p.add_argument("--expect-font",action="append",default=[],metavar="NAME",
                   help="随校样核验 PDF BaseFont 名称，可重复指定 / Check PDF font names with --render")
    p.add_argument("--prior-report",type=Path,help="关联同一副本的上一步 report.json / Carry unresolved findings for this DOCX")
    p.add_argument("--deliver",action="store_true",help="出具配套 DOCX、PDF、兼容性记录及清单，需 --render --trusted")
    p.add_argument("--fit-images",action="store_true",help="仅等比缩小超版心的独立行内图片 / Shrink oversized standalone images")
    p.add_argument("--fix-images",action="store_true",help="将过矮的独立图片段固定行距改为最小值")
    p.add_argument("--align-toc",action="store_true",help="统一简单目录的页码制表位")
    p.add_argument("--toc-right-cm",type=float,help="指定目录右端位置，单位 cm")
    p.add_argument("--insert-toc-after",type=int,help="在指定的独立目录标题段后新建目录，须配合原生目录和可信渲染")
    p.add_argument("--native-toc",action="store_true",help="转换匹配标题的静态目录，配合渲染同步页码")
    p.add_argument("--require-toc",action="store_true",help="要求有一个 Word 目录域")
    p.add_argument("--keep-tables",help="仅使点名的简单短表尽量同页，例如 2,4")
    p.add_argument("--bind-sources",action="store_true",help="简单表尾和图片与紧邻的来源同页")
    p.add_argument("--renderer",choices=("word","libreoffice"),help="选用排版引擎，默认 word。需 --render --trusted")
    p.add_argument("--uno-python",type=Path,help="Linux 上能导入 uno 的 Python 绝对路径")
    p.add_argument("--render",action="store_true",help="验证分页并扫描 PDF")
    p.add_argument("--trusted",action="store_true",help="确认输入可信，允许所选引擎打开临时副本")

    def mapping(p):
        p.add_argument("--map",type=Path,help="本稿角色映射 JSON")
        p.add_argument("--cells",help="表号:表头行数，多表用逗号分隔")

    def library(p):
        p.add_argument("--library",required=True,type=Path)
        p.add_argument("--name",required=True)
        p.add_argument("--version",required=True,help="不可覆盖的版号")

    p = sub("inspect","只读识别角色、样式来源、表格与页面")
    mapping(p)
    p.add_argument("--focus",type=Path,help="只读预检选区，列出可学习参数及限制 / Preview named selections")
    p.add_argument("--preview",action="store_true",help="在本地检查清单中包含段落与表头前 64 字，勿公开")
    p = sub("learn","从模板提取共识属性到新版本",out=False)
    mapping(p)
    library(p)
    p.add_argument("--kind",choices=storage.KINDS,default="generic")
    p.add_argument("--samples",type=Path,help="本模板确认的代表段落 JSON，仅影响指定角色")
    p.add_argument("--capture-structure",action="store_true",help="将显式节页码与表头、拆行规则纳入自动检查")
    p.add_argument("--focus",type=Path,help="仅学习本模板指定文字、简单表格和单元格 / Bound focus-map.json")
    p.add_argument("--rules",type=Path)
    p = sub("revise","派生规则版本，原始版本只读",out=False)
    library(p)
    p.add_argument("--rules",type=Path,required=True)
    p = sub("list","列出模板库已保存的版本",source=False,out=False)
    p.add_argument("--library",type=Path,required=True)
    p = sub("diff","比较两个格式版本",out=False)
    p.add_argument("other",type=Path)
    for command,desc in (("audit","只读检查并生成报告"),("apply","套用到新副本并重读复核")):
        p = sub(command,desc,strict=True)
        mapping(p)
        p.add_argument("--profile",type=Path,help="learn 或 revise 生成的模板版本目录或 profile.json / Use the learned version, not the library root")
        p.add_argument("--focus",type=Path,help="只处理绑定本稿的具名选区，支持 --only / Bound focus-map.json")
        p.add_argument("--native",type=Path,help="本稿的专项 JSON，按专项替换存档配置")
        p.add_argument("--require-bound-plan",action="store_true",help="只接受与当前文档摘要匹配的专项计划")
        p.add_argument("--all-checks",action="store_true",help="追加六个结构专项的检查")
        p.add_argument("--only",help="仅处理指定文字、段落或单元格属性，逗号分隔")
        p.add_argument("--require-coverage",help="逗号分隔的必查属性，缺证据时不通过 / Required coverage keys")
        p.add_argument("--roles",help="仅处理指定角色，逗号分隔")
        p.add_argument("--match-sections",action="store_true",help="已核实多节顺序")
        p.add_argument("--render",action="store_true",help="用本机桌面 Word 导出临时副本校样")
        p.add_argument("--trusted",action="store_true",help="仅用于可信本地文档")
        p.add_argument("--compare-pdf",type=Path,help="另一环境导出的同稿校样")
        p.set_defaults(layout=False,enable_native=False)
        if command=="apply":
            p.add_argument("--layout",action="store_true",help="明确写入页面几何参数")
            p.add_argument("--enable-native",action="store_true",help="执行配置中 apply 为 true 的专项")
    p = sub("fill","替换正文和表格中的双花括号文本槽位")
    p.add_argument("--values",type=Path,required=True)
    p.add_argument("--parts",default="body",help="选择 body,header,footer，默认仅正文和表格")
    p.add_argument("--literal",action="store_true",help="仅在选定页眉页脚中按原文纠错")
    p.add_argument("--expected-count",type=int,help="原文纠错的预期命中次数，按文件部件计")
    p = sub("math","将独占一段的槽位换成可编辑公式")
    p.add_argument("--slot",required=True)
    p.add_argument("--formula",type=Path,required=True)
    p.add_argument("--math-engine",choices=("office","portable"),default="office",help="portable 可离线导入基础 MathML")
    p = sub("scan","逐页检查现有 PDF",strict=True)
    p.add_argument("--expect-cover-lines",action="store_true",help="已知封面字段应带长填写线时启用")
    p.add_argument("--expect-font",action="append",default=[],metavar="NAME",
                   help="核对整份 PDF 是否出现指定的 BaseFont 名称，可重复指定")
    p = sub("compare","比较两份同源 PDF",strict=True)
    p.add_argument("other",type=Path)
    sub("verify-pair","复核交付目录的文件摘要和检查状态 / Verify a delivery folder",out=False,strict=True)
    p = sub("compat","比较同一 DOCX 的 Word 和 LibreOffice 交付目录 / Compare two verified deliveries",strict=True)
    p.add_argument("other",type=Path)
    for command,desc in (("render","用 Word 重开并导出校样"),("convert","用 Word 将旧式 DOC 转为 DOCX 副本")):
        p = sub(command,desc,strict=True)
        p.add_argument("--trusted",action="store_true",required=True)
    for command in (cli,*commands.choices.values()):
        command.batch=batch
    return cli


def template(args):
    cmd = args.command
    if cmd=="list":
        if not args.library.is_dir():
            raise ValueError("指定的模板库不存在")
        result = []
        for k in sorted(args.library.glob("*/*/profile.json")):
            p,_,digest = storage.load_bundle(k)
            result.append(dict(name=p["name"],kind=p["kind"],version=p["version"],
                               sha256=digest,conflicts=len(p["conflicts"]),path=str(k)))
        return result
    if cmd=="diff":
        return storage.diff(storage.load_bundle(args.source)[0],storage.load_bundle(args.other)[0])
    if cmd=="revise":
        p,ev,digest = storage.load_bundle(args.source)
        p.update(name=args.name,version=args.version,parent_sha256=digest)
    else:
        parts,root,digest = read_package(args.source)
        view = engine.describe(parts,root,digest,engine.mapping_for(args.map,digest),args.cells,cmd=="inspect")
        if cmd=="inspect":
            from wordskill.review import review
            with storage.fresh_dir(args.out) as out:
                styles = engine.Styles(parts)
                rows,_ = engine.classify(root,styles,engine.mapping_for(args.map,digest))
                view["object_review"] = review(parts,root,rows)
                view["stories"] = story_index(parts,root,args.preview)
                if args.focus:
                    from wordskill import focus
                    targets = focus.targets(storage.load_json(args.focus),digest)
                    sample = focus.Selection(parts,root,engine.mapping_for(args.map,digest))
                    properties,evidence = sample.observe(targets)
                    view["focus"] = dict(learnable=properties,evidence=evidence)
                if args.preview:
                    from wordskill.roles import text
                    from wordskill.package import W
                    for item,(_,p,_,_) in zip(view["paragraphs"],rows):
                        item["preview"] = text(p)[:64]
                    for item,t in zip(view["tables"],root.find(W+"body").findall(W+"tbl")):
                        tr = t.find(W+"tr")
                        if tr is not None:
                            item["preview"] = " | ".join(text(tc) for tc in tr.findall(W+"tc"))[:64]
                storage.dump(out/"native-plan.json",dict(source_sha256=digest,modules={}))
                storage.dump(out/"focus-map.json",dict(source_sha256=digest,targets=targets if args.focus else {}))
                storage.dump(out/"samples.json",dict(source_sha256=digest,roles={}))
                storage.dump(out/"inspection.json",view)
                storage.dump(out/"map.json",dict(source_sha256=digest,paragraphs={},styles={}))
                from wordskill.guidance import prepare
                advice,suggestion=prepare(view,rows,styles,suggest=not args.map)
                storage.dump(out/"guidance.json",advice)
                if suggestion:
                    storage.dump(out/"suggested-map.json",suggestion)
            return dict(folder=str(args.out),paragraphs=len(view["paragraphs"]),sections=len(view["sections"]),
                        tables=len(view["tables"]),needs_mapping=len(view["review"]),read_only=view["read_only"],
                        warnings=advice["warnings"],body_samples=len(advice["body_samples"]),
                        suggested_headings=len(suggestion["paragraphs"]) if suggestion else 0)
        selection = storage.load_json(args.samples) if args.samples else None
        if args.samples and selection is None:
            raise ValueError("--samples 需要对象")
        p,ev = storage.learn(view,args.name,args.version,args.kind,selection)
        if args.focus:
            if args.cells or args.capture_structure or args.samples:
                raise ValueError("--focus 请独立学习 / Learn named targets separately")
            from wordskill import focus
            choices = focus.targets(storage.load_json(args.focus),digest)
            sample = focus.Selection(parts,root,engine.mapping_for(args.map,digest))
            p["focus"],evidence = sample.learn(choices)
            p.update(roles={},pages={},required=[],conflicts=[],review=[])
            ev = {"_focus":evidence,"_inventory":view["inventory"]}
        ev["_structure"] = view["structure"]
        if args.capture_structure:
            p["native"] = deepcopy(view["structure"]["suggested_native"])
    if args.rules:
        patch=storage.load_json(args.rules)
        if cmd=="learn" and isinstance(patch,dict) and "focus" in patch:
            if set(patch)-{"focus","note"} or args.cells or args.capture_structure or args.samples:
                raise ValueError("选区规则需独立学习 / Learn focus rules separately")
            if not args.focus:
                p.update(roles={},pages={},required=[],conflicts=[],review=[])
                ev={"_inventory":view["inventory"]}
        storage.override(p,patch)
    path = storage.bundle_dir(args.library,args.name,args.version)
    storage.save(path,p,ev)
    return dict(profile=str(path/"profile.json"),roles=list(p["roles"]),focus=list(p.get("focus",{})),conflicts=len(p["conflicts"]),
                needs_mapping=len(p["review"]),sections=len(p["pages"]),
                warnings=[] if p.get("focus") or p["roles"].get("body") else ["body_rules_missing"])


def slots(args):
    parts,root,digest = read_package(args.source)
    if args.source.suffix.lower()!=".docx" or blockers(parts,root):
        raise ValueError("请使用无签名、无保护、无未决修订的 DOCX 副本")
    before = deepcopy(root)
    old = parts.copy()
    if args.command=="fill":
        checks = fill(parts,root,storage.load_json(args.values),args.parts,args.literal,args.expected_count)
        if {k for k in parts if parts[k]!=old.get(k)}!=set(checks[0]["changed_parts"]):
            raise ValueError("非授权页眉页脚部件变化")
        guard(old,parts,before,root,True)
    else:
        from wordskill.mathinput import insert_math
        n = len(list(root.iter(M+"oMath")))
        checks = insert_math(parts,root,args.slot,args.formula,engine=args.math_engine)
        if parts!=old or len(list(root.iter(M+"oMath")))!=n+1:
            raise ValueError("插入的公式数量异常")
    with storage.fresh_dir(args.out) as out:
        path = out/"filled.docx"
        expected_parts = {**parts, MAIN:xml(root)}
        write_package(path,parts,root)
        after,reopened,new_digest = read_package(path)
        if after!=expected_parts or xml(root)!=xml(reopened) or sha(args.source.read_bytes())!=digest:
            raise ValueError("槽位写入后结构发生意外变化")
        checks.append(report.record("scope","reopen","保存副本","通过","重读结构一致","仅修改授权部件"))
        return report.write(out,{"任务":args.command,"原稿 SHA-256":digest,"复查文件 SHA-256":new_digest},checks)


def proofs(args):
    with storage.fresh_dir(args.out) as out:
        meta = {"任务":args.command}
        if args.command=="scan":
            checks = proof.scan_pdf(args.source,expect_cover_lines=args.expect_cover_lines,
                                    expect_fonts=args.expect_font)
        elif args.command=="compare":
            checks = proof.compare_pdf(args.source,args.other)
            meta["第二份校样 SHA-256"] = sha(args.other.read_bytes())
        elif args.command=="render":
            pdf = out/"proof.pdf"
            checks = proof.render_word(args.source,pdf)
            if args.source.suffix.lower()!=".docx":
                checks.extend(proof.scan_pdf(pdf))
            meta["校样 SHA-256"] = sha(pdf.read_bytes())
        else:
            checks = proof.convert_word(args.source,out/"converted.docx")
        meta["输入 SHA-256"] = sha(args.source.read_bytes())
        return report.write(out,meta,checks)


def run(args):
    if args.command in ("verify-pair","compat"):
        from wordskill import pairs
        return pairs.verify(args.source) if args.command=="verify-pair" else pairs.compare(args)
    if args.command=="finish":
        from wordskill import delivery
        return delivery.run(args)
    if args.command=="capabilities":
        from wordskill.coverage import CATALOG, public_index
        return dict(version=__version__,catalog=CATALOG,native=list(storage.NATIVE),**public_index())
    if args.command in ("inspect","learn","revise","list","diff"):
        return template(args)
    if args.command in ("apply","audit"):
        if args.focus:
            from wordskill import focus
            return focus.process(args)
        return engine.process(args)
    if args.command in ("fill","math"):
        return slots(args)
    return proofs(args)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    batch = bool(argv and argv[0]=="--batch")
    cli=parser(batch)
    command=argv[int(batch):]
    if command[:1] in (["apply"],["audit"]) and any(
            s.split("=",1)[0] in ("--library","--rules") for s in command[1:]):
        cli.error("请先用 learn 或 revise 保存模板版本，再用 --profile 指向该版本。"
                  " Use learn or revise with --library and --rules, then pass the saved version via --profile.")
    args = cli.parse_args(argv)
    try:
        result = run(args)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,ET.LxmlError,OverflowError) as exc:
        if batch:
            print(json.dumps(dict(error="operation",message=str(exc))),file=sys.stderr)
        else:
            print(f"操作未完成，{exc}",file=sys.stderr)
        return 1
    # Legacy redirected Windows streams may only accept a local code page.
    # Keep paths lossless and the output valid JSON even after committing files.
    output = json.dumps(result,ensure_ascii=False,indent=2)
    try:
        output.encode(getattr(sys.stdout,"encoding",None) or "utf-8")
    except UnicodeEncodeError:
        output = json.dumps(result,ensure_ascii=True,indent=2)
    print(output)
    if getattr(args,"strict",False) and result["verdict"] not in report.PASS_VERDICTS:
        return 3 if batch else 2
    return 0


if __name__=="__main__":
    # JSON and diagnostics piped to other programs have a stable wire encoding.
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8",errors="backslashreplace")
    sys.exit(main())
