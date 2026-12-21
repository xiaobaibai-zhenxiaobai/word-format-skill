#!/usr/bin/env python3
"""One entry point for an offline Word-format skill."""
import argparse
from copy import deepcopy
from pathlib import Path
import json
import sys
from lxml import etree as ET

from wordskill import __version__, storage, engine, report, proof
from wordskill.package import read_package, write_package, guard, blockers, sha, M, parse, MAIN, xml
from wordskill.blocks import fill


def parser():
    cli = argparse.ArgumentParser(description="学习、保存、复用和验证本地 Word 模板")
    cli.add_argument("--version",action="version",version=__version__)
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

    def mapping(p):
        p.add_argument("--map",type=Path,help="本稿角色映射 JSON")
        p.add_argument("--cells",help="表号:表头行数，多表用逗号分隔")

    def library(p):
        p.add_argument("--library",required=True,type=Path)
        p.add_argument("--name",required=True)
        p.add_argument("--version",required=True,help="不可覆盖的版号")

    p = sub("inspect","只读识别角色、样式来源、表格与页面")
    mapping(p)
    p = sub("learn","从模板提取共识属性到新版本",out=False)
    mapping(p)
    library(p)
    p.add_argument("--kind",choices=storage.KINDS,default="generic")
    p.add_argument("--capture-structure",action="store_true",help="将显式节页码与表头、拆行规则纳入自动检查")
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
        p.add_argument("--profile",type=Path,help="模板版本目录或 profile.json")
        p.add_argument("--native",type=Path,help="本稿的专项 JSON，按专项替换存档配置")
        p.add_argument("--all-checks",action="store_true",help="追加六个结构专项的检查")
        p.add_argument("--only",help="仅处理指定文字或段落属性，逗号分隔")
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
    p = sub("math","将独占一段的槽位换成可编辑公式")
    p.add_argument("--slot",required=True)
    p.add_argument("--formula",type=Path,required=True)
    sub("scan","逐页检查现有 PDF",strict=True)
    p = sub("compare","比较两份同源 PDF",strict=True)
    p.add_argument("other",type=Path)
    for command,desc in (("render","用 Word 重开并导出校样"),("convert","用 Word 将旧式 DOC 转为 DOCX 副本")):
        p = sub(command,desc,strict=True)
        p.add_argument("--trusted",action="store_true",required=True)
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
                storage.dump(out/"inspection.json",view)
                storage.dump(out/"map.json",dict(source_sha256=digest,paragraphs={},styles={}))
            return dict(folder=str(args.out),paragraphs=len(view["paragraphs"]),sections=len(view["sections"]),
                        tables=len(view["tables"]),needs_mapping=len(view["review"]),read_only=view["read_only"])
        p,ev = storage.learn(view,args.name,args.version,args.kind)
        ev["_structure"] = view["structure"]
        if args.capture_structure:
            p["native"] = deepcopy(view["structure"]["suggested_native"])
    if args.rules:
        storage.override(p,storage.load_json(args.rules))
    path = storage.bundle_dir(args.library,args.name,args.version)
    storage.save(path,p,ev)
    return dict(profile=str(path/"profile.json"),roles=list(p["roles"]),conflicts=len(p["conflicts"]),
                needs_mapping=len(p["review"]),sections=len(p["pages"]))


def slots(args):
    parts,root,digest = read_package(args.source)
    if args.source.suffix.lower()!=".docx" or blockers(parts,root):
        raise ValueError("请使用无签名、无保护、无未决修订的 DOCX 副本")
    before = deepcopy(root)
    old = parts.copy()
    if args.command=="fill":
        checks = fill(parts,root,storage.load_json(args.values))
        guard(old,parts,before,root,True)
    else:
        from wordskill.mathinput import insert_math
        n = len(list(root.iter(M+"oMath")))
        checks = insert_math(parts,root,args.slot,args.formula)
        if len(list(root.iter(M+"oMath")))!=n+1:
            raise ValueError("插入的公式数量异常")
    with storage.fresh_dir(args.out) as out:
        path = out/"filled.docx"
        write_package(path,parts,root)
        after,reopened,new_digest = read_package(path)
        if xml(root)!=xml(reopened) or any(after.get(k)!=v for k,v in old.items() if k!=MAIN):
            raise ValueError("槽位写入后结构发生意外变化")
        checks.append(report.record("scope","reopen","保存副本","通过","重读结构一致","未变更其他部件"))
        return report.write(out,{"任务":args.command,"原稿 SHA-256":digest,"复查文件 SHA-256":new_digest},checks)


def proofs(args):
    with storage.fresh_dir(args.out) as out:
        meta = {"任务":args.command}
        if args.command=="scan":
            checks = proof.scan_pdf(args.source)
        elif args.command=="compare":
            checks = proof.compare_pdf(args.source,args.other)
            meta["第二份校样 SHA-256"] = sha(args.other.read_bytes())
        elif args.command=="render":
            pdf = out/"proof.pdf"
            checks = proof.render_word(args.source,pdf)+proof.scan_pdf(pdf)
            meta["校样 SHA-256"] = sha(pdf.read_bytes())
        else:
            checks = proof.convert_word(args.source,out/"converted.docx")
        meta["输入 SHA-256"] = sha(args.source.read_bytes())
        return report.write(out,meta,checks)


def run(args):
    if args.command in ("inspect","learn","revise","list","diff"):
        return template(args)
    if args.command in ("apply","audit"):
        return engine.process(args)
    if args.command in ("fill","math"):
        return slots(args)
    return proofs(args)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = run(args)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,ET.LxmlError,OverflowError) as exc:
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
    if getattr(args,"strict",False) and result["verdict"]!="范围内通过":
        return 2
    return 0


if __name__=="__main__":
    # JSON and diagnostics piped to other programs have a stable wire encoding.
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8",errors="backslashreplace")
    sys.exit(main())
