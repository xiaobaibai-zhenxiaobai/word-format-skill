"""Recheck six scoped properties, three applications and a reverse profile."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"examples"),str(ROOT/"scripts")]
from extended_demo import demo,PROPERTIES
from check_rounds import call,check,pixels
from wordskill import __version__,storage,proof
from wordskill.package import MAIN,W,read_package


def run(args):
    base=args.out.absolute()
    base.mkdir(parents=True,exist_ok=False)
    data=base/"fixture"
    demo(data)
    for name in ("sample","reset"):
        call("learn",data/(name+".docx"),"--focus",data/(name+"-map.json"),"--name",name,
             "--version","v1","--library",base/"library")
    src,plan=data/"draft.docx",data/"draft-map.json"
    parts,original,digest=read_package(src)
    text=lambda tree:[t.text for t in tree.iter(W+"t")]
    options=["--profile",base/"library/sample/v1","--strict","--require-coverage",",".join(PROPERTIES)]
    before,_=call("audit",src,"--focus",plan,*options,"--out",base/"before",allowed=(2,))
    check(before["summary"]=={"不符合":6},"Expected six differences")
    records=[]
    draft=False
    for i in (1,2,3):
        job=base/f"edit-{i}"
        result,_=call("apply",src,"--focus",plan,*options,"--out",job)
        check(result["change_count"]==(6 if i==1 else 0) and result["summary"]=={"通过":6},
              "Scoped edits did not stabilize")
        src,plan=job/"formatted.docx",job/"result-focus.json"
        after,tree,h=read_package(src)
        check(text(tree)==text(original) and after.keys()==parts.keys() and
              {name for name in after if after[name]!=parts[name]}=={MAIN,"word/styles.xml"},
              "Unexpected content change")
        check(not records or h==records[0]["docx_sha256"],"Unstable copy")
        row=dict(round=i,changes=result["change_count"],checked=6,docx_sha256=h)
        if args.renderer:
            pair=base/f"pair-{i}"
            cmd=["finish",src,"--out",pair,"--renderer",args.renderer,"--trusted","--render","--strict","--deliver"]
            if args.uno_python:
                cmd+=["--uno-python",args.uno_python]
            delivery,code=call(*cmd,allowed=(0,2))
            checked,_=call("verify-pair",pair,"--strict",allowed=(code,))
            check(checked["integrity"]=="verified" and proof._digest(pair/"formatted.docx")==h,"Unbound proof")
            image=pixels(pair/"proof.pdf")
            check(len(image)==2 and (not records or image==records[0]["raster_sha256"]),"Unexpected page change")
            row.update(verdict=delivery["verdict"],exit_code=code,pages=len(image),
                       raster_sha256=image,pdf_sha256=proof._digest(pair/"proof.pdf"))
            draft|=bool(code)
        records.append(row)
        print(json.dumps(row),flush=True)
    off,_=call("apply",src,"--focus",plan,"--profile",base/"library/reset/v1","--strict","--out",base/"reset")
    check(off["change_count"]==6 and off["summary"]=={"通过":6},"Explicit reset failed")
    check(proof._digest(data/"draft.docx")==digest,"Original changed")
    storage.dump(base/"rounds.json",dict(version=__version__,renderer=args.renderer or "not_tested",
                 results=records,reset_count=6,mobile="not_tested"))
    return 2 if draft else 0


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out",required=True,type=Path)
    cli.add_argument("--renderer",choices=("word","libreoffice"))
    cli.add_argument("--trusted",action="store_true")
    cli.add_argument("--uno-python")
    args=cli.parse_args()
    if args.renderer and not args.trusted:
        cli.error("Use --trusted for the generated local example")
    if args.uno_python and args.renderer!="libreoffice":
        cli.error("--uno-python requires --renderer libreoffice")
    sys.exit(run(args))

