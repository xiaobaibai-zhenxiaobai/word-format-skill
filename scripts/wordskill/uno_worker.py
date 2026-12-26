"""Run with the local LibreOffice UNO Python. Only process the staged copy.
The private pipe and profile belong to this invocation. No macro or DOCX save.
"""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time


def run(soffice):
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
    proc=subprocess.Popen([soffice,"-env:UserInstallation="+url("profile"),
                           "--headless","--norestore","--nodefault","--nofirststartwizard",
                           "--accept="+conn])
    desk=doc=None
    try:
        for attempt in range(240):
            try:
                remote=resolver.resolve("uno:"+conn)
                break
            except Exception:
                if proc.poll() is not None or attempt==239:
                    raise
                time.sleep(.25)
        desk=remote.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",remote)
        doc=desk.loadComponentFromURL(url("staged.docx"),"_blank",0,
              (prop("Hidden",True),prop("MacroExecutionMode",0),prop("UpdateDocMode",0),prop("Silent",True)))
        if not doc or not doc.supportsService("com.sun.star.text.TextDocument"):
            raise ValueError("Writer could not open input")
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

        params=json.loads(Path("request.json").read_text(encoding="utf8"))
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
        # Writer counts automatic parity pages, even when the default PDF filter skips them.
        options=uno.Any("[]com.sun.star.beans.PropertyValue",(prop("IsSkipEmptyPages",False),))
        doc.storeToURL(url("rendered.pdf"),(prop("FilterName","writer_pdf_Export"),
                       prop("FilterData",options),prop("Overwrite",False)))
        Path("result.json").write_text(json.dumps(dict(pages=pages,positions=positions,tables=tables,
                                              toc_lines=lines,index_count=len(tocs))),encoding="utf8")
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
