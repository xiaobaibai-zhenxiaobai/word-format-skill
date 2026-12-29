"""Compare the skill's numeric bookmarks and REF results with a renderer.

Read only the generated naming convention. Keep prose, unrelated links and
non-numeric field expansions out of the exported observations.
"""
import re
from lxml.etree import iterwalk
from .conventions import grouped_mentions
from .package import W
from .report import record

_NAME = r"Th(?:Table|Fig|Eq)[1-9][0-9]*x*"
_TARGET = re.compile(_NAME)
_REF = re.compile(r'(?i:REF)\s+("?)(%s)\1(?:\s*\\[hH]|\s*\\\*\s*(?i:MERGEFORMAT|CHARFORMAT))*' % _NAME)
_NUMBER = re.compile(r"[0-9]{1,12}[-.][0-9]{1,12}")


def linked_spans(p):
    """Map only visible, complete REF results to offsets in raw(p)."""
    stack=[]
    spans={}
    offset=0

    def close(cmd,start):
        m=_REF.fullmatch(cmd.strip())
        if m and start is not None:
            spans[start,offset]=m[2]

    for event,n in iterwalk(p,events=('start','end')):
        if n.tag==W+'fldSimple':
            if event=='start':
                stack.append([n.get(W+'instr',''),offset])
            elif stack:
                close(*stack.pop())
        elif event=='start':
            if n.tag==W+'fldChar':
                op=n.get(W+'fldCharType')
                if op=='begin':
                    stack.append(['',None])
                elif op=='separate' and stack:
                    stack[-1][1]=offset
                elif op=='end' and stack:
                    close(*stack.pop())
            elif n.tag==W+'instrText' and stack and stack[-1][1] is None:
                stack[-1][0]=(stack[-1][0]+(n.text or ''))[:1024]
            elif n.tag==W+'t':
                offset+=len(n.text or '')
    return spans


def unbound_groups(p,text,kinds,links=None):
    """A pair of already-bound REF results does not need manual relinking."""
    for kind,_,first,second in grouped_mentions(text):
        if kind not in kinds:
            continue
        if links is None:
            links=linked_spans(p)
        if not all(links.get(span,'').startswith('Th'+kind) for span in (first,second)):
            yield first,second


def _value(text):
    if not isinstance(text,str):
        return None
    text=text.strip()
    return text if _NUMBER.fullmatch(text) else "?"


def capture(root):
    """Extract expected number labels, including cache results of forward references."""
    rows={}
    open_marks={}
    seen=set()
    fields=[]

    def entry(name):
        return rows.setdefault(name,dict(label=None,refs=[]))

    def reference(command,result):
        match=_REF.fullmatch(command.strip())
        if match:
            entry(match[2])["refs"].append(_value(result))

    for n in root.iter():
        if n.tag==W+"bookmarkStart":
            name=n.get(W+"name","")
            if not _TARGET.fullmatch(name):
                continue
            row=entry(name)
            key=n.get(W+"id")
            if key is None or name in seen or key in open_marks:
                row["label"]=None
                if key in open_marks:
                    open_marks[key][1]=None
                continue
            seen.add(name)
            if open_marks:
                # Nested or crossing numeric labels are ambiguous. Do not
                # concatenate their fields into a plausible-looking number.
                if len(open_marks)==1:
                    next(iter(open_marks.values()))[1]=None
                open_marks[key]=[name,None]
            else:
                open_marks[key]=[name,""]
        elif n.tag==W+"bookmarkEnd":
            mark=open_marks.pop(n.get(W+"id"),None)
            if mark:
                entry(mark[0])["label"]=_value(mark[1])
        elif n.tag==W+"fldSimple":
            command=n.get(W+"instr","")
            if _REF.fullmatch(command.strip()):
                reference(command,"".join(t.text or "" for t in n.iter(W+"t")))
        elif n.tag==W+"fldChar":
            op=n.get(W+"fldCharType")
            if op=="begin":
                fields.append(["",None])
            elif fields and op=="separate":
                fields[-1][1]=""
            elif fields and op=="end":
                reference(*fields.pop())
        elif n.tag==W+"instrText" and fields and fields[-1][1] is None:
            fields[-1][0]=(fields[-1][0]+(n.text or ""))[:1024]
        elif n.tag==W+"t":
            if len(open_marks)==1:
                mark=next(iter(open_marks.values()))
                if mark[1] is not None:
                    mark[1]=(mark[1]+(n.text or ""))[:64]
            if fields and fields[-1][1] is not None:
                fields[-1][1]=(fields[-1][1]+(n.text or ""))[:64]
    return rows


def compare(expected,observed):
    """Missing observations never count as success. A different visible label fails."""
    result=[]
    for name,row in expected.items():
        actual=observed.get(name,{})
        target=_value(row.get("label"))
        got=_value(actual.get("label"))
        refs=row["refs"]
        rendered=actual.get("refs",[])
        status="verified"
        if target in (None,"?") or got is None or len(refs)!=len(rendered):
            status="unverified"
        if target not in (None,"?"):
            for value in [got,*refs,*rendered]:
                if value is None:
                    if status=="verified":
                        status="unverified"
                elif _value(value)!=target:
                    status="changed"
                    break
        result.append(dict(name=name,expected=target,observed=got,references=len(refs),
                           observed_references=len(rendered),status=status))
    changed=[x["name"] for x in result if x["status"]=="changed"]
    missing=[x["name"] for x in result if x["status"]=="unverified"]
    state="不符合" if changed else "未实测" if missing or not result else "通过"
    check=record("compatibility","QA.native_numbers","DOCX / REF",state,
                 dict(targets=len(result),references=sum(x["references"] for x in result),
                      changed=changed[:12],unverified=missing[:12]),"matching rendered numbers",
                 "核对编号书签和正文引用。若与编辑器读回值不同，请检查章节、编号域及引用后重新出样。")
    return check,result


def check(root,state,findings):
    expected=capture(root)
    if expected:
        finding,rows=compare(expected,state.get("number_readings",{}))
        findings.append(finding)
        state["native_numbers"]=rows
        fixed=[]
        for p in root.iter(W+"p"):
            names=[b.get(W+"name") for b in p.findall(W+"bookmarkStart") if b.get(W+"name") in expected]
            if not names:
                continue
            instructions="".join(x.text or "" for x in p.iter(W+"instrText"))
            if (re.search(r'\bSEQ\s+Th(?:Table|Fig|Eq)C[0-9]+\b',instructions,re.I)
                    and not re.search(r'\bSTYLEREF\b',instructions,re.I)):
                fixed.extend(names)
        if fixed:
            findings.append(record("compatibility","QA.fixed_chapter","DOCX / SEQ","待复核",
                fixed,"check chapter prefix",
                "章号前缀为固定数字。移动或增删章节后请核对前缀、章内序号和正文引用。"))

