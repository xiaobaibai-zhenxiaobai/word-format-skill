"""Structural verification of bookmarks, REF switches, superscripts and cached values."""
from .native_refs import (W, R, REF, PREFIX, TOKEN, val, text, label, sections, plugin,
                          parse, array_like, clear_index, numbers, sha)
import re

def fields(p):
    stack=[]
    for x in p.iter():
        if x.tag==W+'fldChar':
            ty=x.get(W+'fldCharType')
            if ty=='begin':stack.append(['','',True,x.get(W+'fldLock','0') not in ('0','false','off')])
            if ty=='end' and stack:yield stack.pop()
        elif stack and x.tag==W+'instrText':stack[-1][0]+=x.text or ''
        elif stack and x.tag==W+'t' and x.text:
            stack[-1][1]+=x.text
            stack[-1][2]&=val(x.getparent().find(W+'rPr/'+W+'vertAlign'))=='superscript'

def raised_positions(p):
    # A superscript elsewhere in the paragraph does not make A[1] a citation.
    out=set();offset=0
    for t in p.iter(W+'t'):
        s=t.text or ''
        if val(t.getparent().find(W+'rPr/'+W+'vertAlign'))=='superscript':
            out.update(range(offset,offset+len(s)))
        offset+=len(s)
    return out

def scan_tree(parts,doc):
    rel={} if 'word/_rels/document.xml.rels' not in parts else {x.get('Id'):x.get('Target') for x in parse(parts['word/_rels/document.xml.rels'])}
    refs=[];occ=[];notes=[];bad=[];risk=[];live=[];groups=set()
    if plugin(doc):
        bad.append('含插件或书目管理器域，保留并由原工具核验')
    for zone,i,p in sections(doc):
        if zone=='tail':continue
        t=text(p);style=val(p.find(W+'pPr/'+W+'pStyle'))
        if re.match(r'(?i)(toc|目录)\s*\d',style):continue
        if zone=='refs':
            keys=label(p);num=val(p.find(W+'pPr/'+W+'numPr/'+W+'numId'))
            prefix=PREFIX.match(t)
            if not keys and not prefix:
                notes.append('段 %d 非本工具的编号或连续条目，须核对'%i);continue
            n=int(prefix[1]) if prefix else len(refs)+1
            key=keys[0] if len(keys)==1 else ''
            if not key or not num or num=='0' or prefix:bad.append('第 %s 条缺少自动编号或唯一书签'%n)
            if key:
                starts=[x for x in p.iter(W+'bookmarkStart') if x.get(W+'name')==key]
                if len(starts)!=1 or not any(e.get(W+'id')==starts[0].get(W+'id') for e in p.iter(W+'bookmarkEnd')):bad.append('书签不完整 '+key)
                if key!='Bib_'+sha(t.encode())[:24]:notes.append('第 %s 条内容与原书签不符，重核关联'%n)
                groups.add(num)
            urls=[rel.get(x.get(R+'id'),'') for x in p.iter(W+'hyperlink') if x.get(R+'id')]
            for code,_,_,_ in fields(p):
                m=re.match(r'^\s*HYPERLINK\s+"?(https?://[^\s"]+)',code,re.I)
                if m:urls.append(m[1])
            refs.append(dict(n=n,key=key,entry=PREFIX.sub('',t),url=urls[0] if urls else '',paragraph=i))
            continue
        native=[]
        for code,shown,up,locked in fields(p):
            m=REF.search(code)
            if not m or not m[1].startswith('Bib_'):continue
            key=m[1];native.append((key,shown));live.append((key,shown))
            if locked or not up or not all('\\'+switch in code.split() for switch in ('n','h')):
                bad.append('段 %d 的 REF 缺上标、跳转、编号开关或被锁定'%i)
        matches=list(TOKEN.finditer(t))
        if re.search(r'文献.{0,20}\d+(\.\d+)?\s*%|研究(显示|表明|指出)|据.{0,12}统计',t) and not matches:
            risk.append(dict(paragraph=i,claim=t[:145]))
        if not matches and not native:continue
        ids=[];raised=raised_positions(p)
        for mt in matches:
            if array_like(t,mt.start()) and mt.start() not in raised:
                if not clear_index(t,mt):notes.append('段 %d 偏移 %d 的 %s 可能是英文引文或数组，请核对'%(i,mt.start(),mt[0]))
                continue
            try:ids.extend(numbers(mt[1]))
            except ValueError:notes.append('段 %d 数字范围待核'%i)
        if not ids and not native:continue
        if [x[1] for x in native]!=['[%s]'%v for v in ids]:bad.append('段 %d 存在静态编号、缺域或显示异常'%i)
        for j,n in enumerate(ids):
            key=native[j][0] if j<len(native) else ''
            occ.append(dict(n=n,key=key,paragraph=i,slot=j+1,context=t))
    order=[r['n'] for r in refs];seen=list(dict.fromkeys(a['n'] for a in occ))
    if order!=list(range(1,len(refs)+1)):notes.append('文后编号重复、缺失或错序')
    if seen!=order:notes.append('正文首次出现顺序、缺引或未引条目需核对')
    if len(set(r['entry'] for r in refs))!=len(refs):notes.append('文后重复条目')
    if len(groups)>1:bad.append('书目使用多个编号列表')
    for a in occ:
        if a['key'] and (not 1<=a['n']<=len(refs) or a['key']!=refs[a['n']-1]['key']):notes.append('显示编号与目标书签不匹配，段 '+str(a['paragraph']))
    for key in set(k for k,v in live):
        if sum(x.get(W+'name')==key for x in doc.iter(W+'bookmarkStart'))!=1:bad.append('重复或失效书签 '+key)
    for p in doc.find(W+'body').iter(W+'p'):
        if p.getparent().tag!=W+'body' and TOKEN.search(text(p)):notes.append('表格、文本框等非顶层段落含疑似引文，需独立核对');break
    for name in ('word/footnotes.xml','word/endnotes.xml'):
        if name in parts and TOKEN.search(text(parse(parts[name]))):notes.append(name+' 有疑似引文，需独立核对')
    return dict(references=refs,occurrences=occ,risks=risk,
                mapping=list(dict.fromkeys(notes)),native=list(dict.fromkeys(bad)),fields=live)

