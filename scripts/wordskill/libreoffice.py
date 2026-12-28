"""Explicit Linux Writer backend for finish. No desktop session or shared profile."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
from . import proof, toc, number_labels
from .package import W, read_package, write_package
from .report import record


def _runtime(python):
    if not sys.platform.startswith("linux"):
        raise ValueError("LibreOffice proof currently requires Linux.")
    binary=shutil.which("soffice") or shutil.which("libreoffice")
    if not binary:
        raise ValueError("Install LibreOffice Writer (soffice) and the matching Python UNO bridge.")
    office=Path(binary).resolve()
    candidates=([Path(python)] if python else
                [office.with_name("python"),Path("/usr/bin/python3"),Path(sys.executable)])
    for p in candidates:
        if p.is_absolute() and p.is_file() and os.access(p,os.X_OK):
            return office,p
    raise ValueError("Use --uno-python /absolute/path/to/python with a matching UNO bridge.")


def _stage(work):
    # Never include a user path, document text or UNO traceback in the message.
    stages={"uno":"加载 UNO","connect":"连接 Writer","open":"打开副本","refresh":"刷新目录与分页",
            "measure":"定位表格与来源","export":"导出 PDF","close":"关闭副本","unknown":"未记录"}
    key="unknown"
    try:
        with (work/"step.txt").open("rb") as f:
            value=f.read(16).decode("ascii")
        if value in stages:
            key=value
    except (OSError,UnicodeError):
        pass
    return f"{stages[key]} / {key}"


def _worker(work,office,python):
    env=dict(os.environ,HOME=str(work),TMPDIR=str(work),XDG_CACHE_HOME=str(work/"cache"),
             XDG_CONFIG_HOME=str(work/"config"),SAL_USE_VCLPLUGIN="svp",
             PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1")
    for k in ("PYTHONPATH","PYTHONHOME","URE_BOOTSTRAP","UNO_PATH","PYTHONSTARTUP"):
        env.pop(k,None)
    script=Path(__file__).resolve().with_name("uno_worker.py")
    proc=subprocess.Popen([str(python),str(script),str(office)],cwd=work,env=env,
                           start_new_session=True,stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        try:
            # Cover a cold 150s UNO connection and a separate layout/export budget.
            _,errors=proc.communicate(timeout=360)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("LibreOffice 校样超时 / proof timed out. "+_stage(work)) from exc
        if proc.returncode:
            reason=("Install python3-uno or select --uno-python." if b"No module named 'uno'" in errors
                    else "Writer connection timed out." if b"Writer connection timed out" in errors
                    else "Check Writer, UNO, fonts, input and index stability.")
            raise ValueError("LibreOffice proof failed. "+_stage(work)+". "+reason)
    except BaseException:
        # The worker owns a new process group. Never terminate other office sessions.
        try:
            os.killpg(proc.pid,signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait()
        raise


def render(src,out_pdf,*,delivery,python=None):
    from .delivery import _anchors
    proof._libraries()
    parts,root,_=read_package(src)
    proof._preflight(parts,root)
    office,exe=_runtime(python)
    with tempfile.TemporaryDirectory(prefix="wfs-lo-") as folder:
        work=Path(folder).resolve()
        bindings=_anchors(root)
        tables=root.find(W+"body").findall(W+"tbl")
        count=len(tables) if len(tables)==sum(1 for _ in root.iter(W+"tbl")) else -1
        (work/"request.json").write_text(json.dumps(dict(bindings=bindings,tables=count,
                                             numbers=list(number_labels.capture(root)))),encoding="utf8")
        write_package(work/"staged.docx",parts,root)
        _worker(work,office,exe)
        data=json.loads((work/"result.json").read_text(encoding="utf8"))
        with proof._pdf(work/"rendered.pdf") as doc:
            if not len(doc) or len(doc)!=data["pages"]:
                raise ValueError("LibreOffice pagination differs from PDF.")
        if data["index_count"]!=toc._field_count(root):
            raise ValueError("LibreOffice did not import the same TOC fields.")
        with (work/"rendered.pdf").open("rb") as source,out_pdf.open("xb") as target:
            shutil.copyfileobj(source,target)
        delivery.update(data)
    results=[record("visual-qa","LO.layout","LibreOffice","通过",data["pages"],"PDF",
                    "连续刷新后的目录与页数稳定，已核对导出页数。")]
    if len(data["tables"])!=count:
        results.append(record("tables","LO.tables","LibreOffice","未实测",len(data["tables"]),count,
                              "无法可靠对应全部表格，请核对校样。"))
    for t in data["tables"]:
        if t["first"]!=t["last"]:
            results.append(record("tables","LO.span","Table "+str(t["number"]),"待复核",t,"header + rows",
                                  "请检查续页表头和跨页行。"))
    return results
