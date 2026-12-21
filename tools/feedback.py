"""Make an offline, editable feedback draft. No network or third-party dependencies."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from wordskill import __version__
from wordskill.report_en import STATUS, VERDICT, WARNINGS

TOPICS = {
    "install": ("安装与升级", "Installation and upgrades"),
    "template": ("学习模板与识别段落", "Templates and paragraph roles"),
    "format": ("格式或文档内容", "Formatting or document content"),
    "native": ("编号、引用与表格", "Numbering, references and tables"),
    "proof": ("校样与跨环境显示", "Rendering and cross-environment layout"),
    "report": ("验收与翻译", "Reports and translation"),
    "idea": ("改进建议", "Feature request"),
}


def unique_pairs(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):
        raise ValueError("Duplicate key")
    return obj


def count(value):
    return type(value) is int and 0<=value<=1_000_000_000


def load_summary(path):
    # Never read the document, full report, logs or any neighbouring files.
    if path.name!="summary.json" or not path.is_file() or path.is_symlink():
        raise ValueError("Expected summary.json")
    with path.open("rb") as f:
        data=f.read(8193)
    if len(data)>8192:
        raise ValueError("Summary too large")
    s=json.loads(data.decode("utf-8-sig"),object_pairs_hook=unique_pairs)
    if (not isinstance(s,dict) or set(s)-{"warning_codes"}!={"version","zh","en"}
            or s["version"]!=__version__):
        raise ValueError("Use a summary created with this version")
    codes=s.get("warning_codes",[])
    if (not isinstance(codes,list) or not all(isinstance(k,str) and k in WARNINGS for k in codes)
            or len(codes)!=len(set(codes))):
        raise ValueError("Unexpected warning codes")
    for lang in ("zh","en"):
        row=s[lang]
        if (not isinstance(row,dict) or set(row)!={"verdict","summary","change_count"}
                or not count(row["change_count"]) or not isinstance(row["summary"],dict)
                or not all(count(v) for v in row["summary"].values())):
            raise ValueError("Unexpected summary fields")
    zh,en=s["zh"],s["en"]
    if (zh["verdict"] not in tuple(VERDICT) or en["verdict"]!=VERDICT[zh["verdict"]]
            or zh["change_count"]!=en["change_count"] or not zh["summary"].keys()<=STATUS.keys()
            or en["summary"]!={STATUS[k]:n for k,n in zh["summary"].items()}):
        raise ValueError("Unexpected values or mismatched translations")
    return s


def draft(language,topic,summary=None):
    def tr(zh,en):
        return zh if language=="zh" else en

    os_name={"win32":"Windows","darwin":"macOS","linux":"Linux"}.get(sys.platform,"Other")
    title=tr(*TOPICS[topic])
    lines=[f"# Word Format Skill v{__version__} · {title}","",
           tr("本地草稿。请用合成数据填写，检查后自行决定是否分享。",
              "Local draft. Use synthetic data and review before sharing."),
           tr("不要公开漏洞或隐私事件的细节。先查看安装包中的 SECURITY.md。",
              "Do not post vulnerability or privacy incident details publicly. Read SECURITY.md in the package first."),"",
           f"- {os_name} · Python {sys.version_info.major}.{sys.version_info.minor}"]
    if summary:
        data=load_summary(summary)
        info=data[language]
        lines.append("- "+info["verdict"]+" · "+str(info["change_count"])+tr(" 处修改"," changes"))
        lines.extend(f"- {label} × {n}" for label,n in sorted(info["summary"].items()))
        lines.extend("- "+code for code in data.get("warning_codes",[]))
    lines.extend(["","## "+tr("复现信息","Reproduction"),"",
                  "- "+tr("使用的命令、语言及办公软件版本","Command, language and office suite version"),
                  "- "+tr("最小合成示例与复现步骤","Smallest synthetic example and steps"),
                  "- "+tr("预期结果","Expected result"),
                  "- "+tr("实际结果、退出码与检查编号","Actual result, exit code and check code"),
                  "- "+tr("能否稳定复现，是否影响原文","Repeatability and impact on document content"),"",
                  "- [ ] "+tr("已去掉真实文档、个人信息、路径、完整报告和凭据。",
                              "I removed real documents, personal details, paths, full reports and credentials.")])
    return "\n".join(lines)+"\n"


def main(argv=None):
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--language",choices=("zh","en"),required=True)
    cli.add_argument("--topic",choices=TOPICS,required=True)
    cli.add_argument("--summary",type=Path,help="Optional summary.json from this version")
    cli.add_argument("--out",type=Path,required=True,help="New .md file in an existing folder")
    args=cli.parse_args(argv)
    zh=args.language=="zh"
    if args.out.suffix.lower()!=".md":
        cli.error("请选择新的 .md 文件" if zh else "Choose a new .md file")
    try:
        text=draft(args.language,args.topic,args.summary)
    except (ValueError,OSError,RecursionError):
        cli.error("请使用本版本的原始 summary.json，或省略 --summary" if zh
                  else "Use a matching summary.json or omit --summary")
    try:
        with args.out.open("x",encoding="utf-8",newline="\n") as f:
            f.write(text)
    except OSError:
        cli.error("无法写入。请在可写目录中使用新文件名" if zh
                  else "Use a new filename in an existing writable folder")
    print("已在本地生成草稿，未发送。" if zh else "Local draft saved. Nothing sent.")


if __name__=="__main__":
    # A legacy Windows pipe may otherwise fail after the draft is already saved.
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,"reconfigure") and not stream.isatty():
            stream.reconfigure(encoding="utf-8",errors="backslashreplace")
    main()
