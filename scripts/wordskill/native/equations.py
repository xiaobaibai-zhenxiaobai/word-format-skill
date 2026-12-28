"""Layout native Word equation and separate right-side live number using actual section width."""
import re
from collections import defaultdict
from .field_utils import (W,M,F,find,make,value,new,txt,raw,Sequence,issue,instr,bind_refs,
                         inspect_links,literal)
LABEL=re.compile(r'^\s*[（(]\s*(?P<number>(?P<chapter>\d+)\s*[-.．－]\s*(?P<seq>\d+))\s*[）)]\s*$')
REF=re.compile(r'(?:公式|式|\b(?:eq\.?|equation|gleichung|gl\.|équation|ecuación|equazione))'
               r'\s*[（(]\s*(?P<number>(?P<chapter>\d+)\s*[-.．－]\s*(?P<seq>\d+))\s*[）)]',re.I)

def section_widths(root):
    widths={}
    for section,paras in F.section_map(find(root,'body')):
        cols=find(section,'cols')
        if cols is not None and (int(cols.get(W+'num','1'))!=1 or len(cols.findall(W+'col'))>1):continue
        size=find(section,'pgSz');mar=find(section,'pgMar')
        if size is None or mar is None or any(W+k not in mar.attrib for k in ('left','right')):continue
        width=int(size.get(W+'w','0'))-sum(int(mar.get(W+k,'0')) for k in ('left','right','gutter'))
        if width>2000:widths.update(dict.fromkeys(paras,width))
    return widths

def paragraph_alignment(p,styles,defaults):
    # Saving in Word can erase direct "left" when inherited from Normal.
    pr=find(p,'pPr');seen=set()
    sid=value(pr,'pStyle') or next((name for name,s in styles.items()
        if s.get(W+'type')=='paragraph' and s.get(W+'default') in ('true','1','on')),'')
    chain=[pr]
    while sid in styles and sid not in seen:
        seen.add(sid);st=styles[sid];chain.append(find(st,'pPr'));sid=value(st,'basedOn')
    chain.append(defaults)
    bidi=next((find(n,'bidi') for n in chain if find(n,'bidi') is not None),None)
    if bidi is not None and bidi.get(W+'val','1') not in ('0','false','off'):return 'bidi'
    return next((value(a,'jc') for a in chain if value(a,'jc')),'left')

def alignment(p,width,fix,styles,defaults):
    pr=find(p,'pPr')
    target=[('center',str(width//2)),('right',str(width))]
    tabs=find(pr,'tabs')
    matches=tabs is not None and [(t.get(W+'val'),t.get(W+'pos')) for t in tabs.findall(W+'tab')]==target
    order=[node.tag for node in p.iter() if node.tag in (W+'tab',M+'oMath') and node.getparent().tag in (W+'r',W+'p')]
    ok=(paragraph_alignment(p,styles,defaults) in ('left','start') and matches and order==[W+'tab',M+'oMath',W+'tab'])
    if fix:
        pr=make(p,'pPr')
        make(pr,'jc',val='left')
        make(pr,'ind',left=0,right=0,firstLine=0,leftChars=0,rightChars=0,firstLineChars=0,hanging=None,hangingChars=None)
        make(pr,'keepLines',val=1)
        tabs=make(pr,'tabs');tabs.clear()
        for align,at in target:tabs.append(new('tab',val=align,pos=at))
    return ok

def simple_formula(p,allow_unwrap):
    wrapper=p.find(M+'oMathPara')
    maths=list(p.iter(M+'oMath'))
    wrapper_ok=(wrapper is None or (allow_unwrap and len(p.findall(M+'oMathPara'))==1
                and len(wrapper.findall(M+'oMath'))==1
                and all(ch.tag in (M+'oMathParaPr',M+'oMath') for ch in wrapper)
                and all(ch.tag==M+'jc' for pr in wrapper.findall(M+'oMathParaPr') for ch in pr)))
    return (wrapper_ok and len(maths)==1 and all(ch.tag in (W+'pPr',W+'r',M+'oMath',M+'oMathPara') for ch in p)
            and all(next(p.iter(M+t),None) is None for t in ('eqArr','brk'))
            and all(c.tag in (W+'rPr',W+'t',W+'tab') for r in p.findall(W+'r') for c in r)
            and all(not txt(r) for r in list(p)[:p.index(wrapper if wrapper is not None else maths[0])] if r.tag==W+'r'))

def run(parts,root,rows,options,emit):
    from ..styles import Styles
    cascade = Styles(parts)
    apply=options.get('apply') is True
    seq=Sequence(parts,root,options.get('separator','-'),fixed_chapters=options.get('fixed_chapters'))
    defaults=F.parse(parts['word/styles.xml']).find(W+'docDefaults/'+W+'pPrDefault/'+W+'pPr') if 'word/styles.xml' in parts else None
    targets={}; old=defaultdict(list); count=0
    allow_unwrap=options.get('unwrap_display') is True
    widths=section_widths(root)
    native=any(role=='equation' and re.search(r'\bSEQ\s+',instr(p),re.I) for i,p,role,_ in rows)
    # A protected item would not increment Word's SEQ counter. A later
    # editable formula would then renumber to the same value after refresh.
    blocked=set();chapter=None
    for i,p,role,_ in rows:
        if role=='h1':chapter=i
        elif role=='back':chapter=None
        if role!='equation':continue
        text=raw(p)
        if not text.strip() and options.get('number_unlabelled') is not True:continue
        if ((text.strip() and not LABEL.fullmatch(text)) or not widths.get(p) or
                not simple_formula(p,allow_unwrap)):blocked.add(chapter)
    chapter=None
    for i,p,role,_ in rows:
        if role=='h1':chapter=i
        elif role=='back':chapter=None
        seq.boundary(p,role,i)
        if role!='equation':
            if role in ('image','inline','body') and next(p.iter(M+'oMath'),None) is not None and not txt(p):
                issue(emit,'equations.unclassified',i,p,'无独立编号','明确独立公式后指定 equation 角色')
            continue
        count+=1
        text=raw(p); m=LABEL.fullmatch(text)
        if not seq.active or (not m and text.strip()):
            issue(emit,'equations.protect',i,p,text[:40] or '未编号','单一公式和章内编号','待复核','章号或标签不明确，未修改')
            continue
        if not m and options.get('number_unlabelled') is not True:
            issue(emit,'equations.unlabelled',i,p,'无编号','确认是否需要编号')
            continue
        seq.counts['Eq']+=1
        expected=seq.separator.join(map(str,(seq.chapter,seq.counts['Eq'])))
        present=m['number'] if m else '无编号'
        if m:
            key=('Eq',int(m['chapter']),int(m['seq']))
            old[key].append(i)
        width=widths.get(p)
        already=bool(re.search(r'\bSEQ\s+',instr(p),re.I))
        wrapper=p.find(M+'oMathPara')
        maths=list(p.iter(M+'oMath'))
        simple=simple_formula(p,allow_unwrap)
        bm=None
        if already:
            seq.review_prefix(p,i,emit,'equations')
            names=[b.get(W+'name','') for b in p.iter(W+'bookmarkStart') if b.get(W+'name','').startswith('ThEq')]
            if len(names)==1:bm=names[0]
        allowed=chapter not in blocked and not native
        safe=simple and width and allowed
        fix=bool(apply and safe)
        if fix and cascade.sample(p).get("line_rule")=="exact" and tall_math(p):
            # Preserve the nominal minimum. Word can grow the line box for
            # integral limits or fractions instead of clipping the glyphs.
            metrics=cascade.sample(p)
            pr=make(p,"pPr")
            make(pr,"snapToGrid",val=0)
            make(pr,"contextualSpacing",val=0)
            make(pr,"spacing",lineRule="atLeast",line=round(20*max(metrics.get("line_pt",0),20)),
                 before=round(20*max(metrics.get("before_pt",0),6)),
                 after=round(20*max(metrics.get("after_pt",0),6)),
                 beforeAutospacing=0,afterAutospacing=0)
            issue(emit,"equations.height",i,p,"固定行距","保持原值并允许撑高","已修复",
                  "分式、矩阵和积分容易与相邻文字相撞，需核对实际校样")
        ok=bool(width and alignment(p,width,fix,seq.styles,defaults))
        if fix:
            exemplar=next((r for r in p.findall(W+'r') if txt(r)),None)
            bm,fields=seq.number('Eq',i,exemplar)
            for r in p.findall(W+'r'):p.remove(r)
            if wrapper is not None:
                wrapper.addprevious(maths[0]);p.remove(wrapper)
            maths[0].addprevious(literal('\t'))
            left,right=('(',')') if m and text.strip().startswith('(') else ('（','）')
            p.extend([literal('\t'),literal(left,exemplar),*fields,literal(right,exemplar)])
        reason='按节内宽度设置居中和右对齐制表位，核对长式溢出'
        if fix and wrapper is not None:reason+='，已将单个显示块转为同段原生公式，请核对行内字形变化'
        if not safe and not already:reason='本章存在受保护公式或已有序列，整组保留以免 Word 刷新后重号'
        issue(emit,'equations.layout',i,p,'已设双制表位' if ok else '未确认双制表位',
              '公式居中，编号右齐','已修复' if fix else '通过' if ok else '待复核',reason,'（'+expected+'）')
        if bm:
            detail='书签 '+bm
        elif already:
            detail='保留已有编号域，未识别到唯一的公式书签'
        elif safe and not apply:
            detail='只读检查保留手打编号，不创建书签。请核对编号和写入授权。'
        else:
            detail=reason
        issue(emit,'equations.sequence',i,p,present,expected,'已修复' if fix else '通过' if present==expected and already else '待复核',
              detail,'（'+expected+'）')
        targets[i]=('Eq',expected,bm)
    for (kind,chapter,n),ids in old.items():
        if len(ids)>1:
            emit('equations.duplicate','原段 '+','.join(map(str,ids)),f'{chapter}-{n}','章内唯一编号',
                 '已修复' if apply and all(targets[j][2] for j in ids) and not native else '待复核',
                 '原公式号重复，逐一核实历史引用')
    if not count:emit('equations','正文','无独立公式','按公式情况检查','未适用')
    bind_refs(rows,options,emit,REF,lambda m:'Eq',targets,old,'equations')
    inspect_links(root,rows,emit,'equations',('ThEq',))


def tall_math(p):
    return any(n.tag in {M+t for t in ("f","rad","nary","m","eqArr","limLow","limUpp","sSubSup")}
               for n in p.iter())
