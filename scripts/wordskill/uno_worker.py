"""Run with the local LibreOffice UNO Python. Only process the staged copy.
The private pipe and profile belong to this invocation. No macro or DOCX save.
"""
import json
import os
import re
from pathlib import Path
import secrets
import subprocess
import sys
import time


def _step(name):
    # Only a fixed stage name goes to the private worker directory.
    Path("step.txt").write_text(name,encoding="ascii")


def _connect(resolver,proc,channel,limit=150.):
    """Wait for this launch only. Never restart Writer or retry document edits."""
    deadline=time.monotonic()+limit
    while True:
        try:
            return resolver.resolve("uno:"+channel)
        except Exception as error:
            if proc.poll() is not None:
                raise
            remaining=deadline-time.monotonic()
            if remaining<=0:
                raise TimeoutError("Writer connection timed out") from error
            time.sleep(min(.25,remaining))


def _numbers(doc,names):
    """Read the current Writer bookmark text and ordinary text REF results only."""
    def value(s):
        if not isinstance(s,str):
            return None
        s=s.strip()
        return s if re.fullmatch(r"[0-9]{1,12}[-.][0-9]{1,12}",s) else "?"

    result={name:dict(label=None,refs=[]) for name in names}
    marks=doc.getBookmarks()
    for name,row in result.items():
        try:
            if marks.hasByName(name):
                row["label"]=value(marks.getByName(name).Anchor.String)
        except Exception:
            pass  # A missing reading must remain unverified.
    try:
        fields=doc.getTextFields().createEnumeration()
        while fields.hasMoreElements():
            f=fields.nextElement()
            name=getattr(f,"SourceName",None)
            # UNO bookmark source and plain reference text. Exclude page
            # references, relative positions and numbered paragraph fields.
            if (name in result and getattr(f,"ReferenceFieldSource",None)==2
                    and getattr(f,"ReferenceFieldPart",None)==2):
                result[name]["refs"].append(value(f.getPresentation(False)))
    except Exception:
        for row in result.values():
            row["refs"]=[None]
    return result


def run(soffice):
    _step("uno")
    import uno
    from com.sun.star.beans import PropertyValue

    def prop(name,value):
        p=PropertyValue()
        p.Name,p.Value=name,value
        return p

    def url(name):
        return uno.systemPathToFileUrl(str(Path(name).absolute()))

    conn="pipe,name=wfs"+secrets.token_hex(16)+";urp;StarOffice.ComponentContext"
    ctx=uno.getComponentContext()
    resolver=ctx.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver",ctx)
    _step("connect")
    proc=subprocess.Popen([soffice,"-env:UserInstallation="+url("profile"),
                           "--headless","--norestore","--nodefault","--nofirststartwizard",
                           "--accept="+conn])
    desk=doc=None
    try:
        remote=_connect(resolver,proc,conn)
        desk=remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",remote)
        _step("open")
        doc=desk.loadComponentFromURL(url("staged.docx"),"_blank",0,
              (prop("Hidden",True),prop("MacroExecutionMode",0),prop("UpdateDocMode",0),prop("Silent",True)))
        if not doc or not doc.supportsService("com.sun.star.text.TextDocument"):
            raise ValueError("Writer could not open input")
        _step("refresh")
        indices=doc.getDocumentIndexes()
        tocs=[indices.getByIndex(i) for i in range(indices.getCount())
              if indices.getByIndex(i).supportsService("com.sun.star.text.ContentIndex")]
        if len(tocs)>1:
            raise ValueError("Multiple TOCs")
        controller=doc.getCurrentController()
        cursor=controller.getViewCursor()
        previous=None
        for _ in range(4):
            for index in tocs:
                index.update()
            cursor.jumpToLastPage()
            pages=int(cursor.Page)
            lines=[s.strip() for index in tocs for s in index.Anchor.String.splitlines()
                   if "\t" in s and s.strip()]
            if (pages,lines)==previous:
                break
            previous=pages,lines
        else:
            raise ValueError("Layout not stable")

        def page(rng):
            try:
                cursor.gotoRange(rng,False)
                return int(cursor.Page)
            except Exception:
                return 0

        def bookmark(name):
            marks=doc.getBookmarks()
            return page(marks.getByName(name).Anchor.Start) if marks.hasByName(name) else 0

        _step("measure")
        params=json.loads(Path("request.json").read_text(encoding="utf8"))
        numbers=_numbers(doc,params["numbers"]) if params.get("numbers") else {}
        positions=[dict(paragraph=x["paragraph"],kind=x["kind"],objectPage=bookmark(x["anchor"]),
                        sourcePage=bookmark(x["source"])) for x in params["bindings"]]
        tables=[]
        objs=doc.getTextTables()
        if objs.getCount()==params["tables"]:
            for i in range(objs.getCount()):
                table=objs.getByIndex(i)
                cells=table.getCellNames()
                if not cells:
                    continue
                first=page(table.getCellByName(cells[0]).Start)
                last=page(table.getCellByName(cells[-1]).End)
                if 0<first<=last<=pages:
                    tables.append(dict(number=i+1,first=first,last=last,repeatHeader=bool(table.RepeatHeadline)))
        _step("export")
        # Writer counts automatic parity pages, even when the default PDF filter skips them.
        options=uno.Any("[]com.sun.star.beans.PropertyValue",(prop("IsSkipEmptyPages",False),))
        doc.storeToURL(url("rendered.pdf"),(prop("FilterName","writer_pdf_Export"),
                       prop("FilterData",options),prop("Overwrite",False)))
        Path("result.json").write_text(json.dumps(dict(pages=pages,positions=positions,tables=tables,
                                              toc_lines=lines,index_count=len(tocs),number_readings=numbers)),encoding="utf8")
        _step("close")
    finally:
        try:
            if doc:
                doc.close(True)
        finally:
            if desk:
                desk.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(5)


if __name__=="__main__":
    run(sys.argv[1])
