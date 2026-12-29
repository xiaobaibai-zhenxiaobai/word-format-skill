"""Test a local Writer interpreter without opening a document or starting Writer."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def isolated_env(work):
    env=dict(os.environ,HOME=str(work),TMPDIR=str(work),XDG_CACHE_HOME=str(work/"cache"),
             XDG_CONFIG_HOME=str(work/"config"),SAL_USE_VCLPLUGIN="svp",
             PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1")
    for k in ("PYTHONPATH","PYTHONHOME","URE_BOOTSTRAP","UNO_PATH","PYTHONSTARTUP"):
        env.pop(k,None)
    return env


def _usable(p):
    if not p.is_absolute() or not p.is_file() or not os.access(p,os.X_OK):
        return False
    try:
        with tempfile.TemporaryDirectory(prefix="wfs-uno-probe-") as folder:
            cmd=("import uno; from com.sun.star.beans import PropertyValue; "
                 "print('WFS-UNO-READY' if uno.getComponentContext() is not None else 'NO')")
            proc=subprocess.run([str(p),"-B","-c",cmd],cwd=folder,env=isolated_env(Path(folder)),
                                timeout=12,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL)
            return proc.returncode==0 and proc.stdout.strip()==b"WFS-UNO-READY"
    except (OSError,subprocess.TimeoutExpired):
        return False


def locate(python=None):
    if not sys.platform.startswith("linux"):
        return "not_applicable",None,None
    binary=shutil.which("soffice") or shutil.which("libreoffice")
    if not binary:
        return "writer_missing",None,None
    office=Path(binary).resolve()
    candidates=([Path(python)] if python else
                [office.with_name("python"),Path("/usr/bin/python3"),Path(sys.executable)])
    for p in dict.fromkeys(candidates):
        if _usable(p):
            return "available",office,p
    return "unavailable",office,None
