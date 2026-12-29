"""Audit manual heading sequences. Convert confirmed regular outlines to one native list."""
import re,uuid
from ..conventions import CHAPTER_LABELS, CHAPTER_PREFIX, QUANTITY
from lxml import etree as E
from .field_utils import (W,F,raw,txt,CHAPTER,LEVEL,chinese_num,settings,list_info,
                         simple_prefix,replace,new,issue,find,make,value,literal)

MANUAL_PREFIX = re.compile(
    r'^(?:[（(一二三四五六七八九十\d第]|'
    r'(?:chapter|part|section|kapitel|chapitre|capítulo|capitolo|appendix|annex|annexe|anhang|appendice|apéndice)\b|'
    r'(?:[ivxlcdm]+|[a-z][.）)])(?:[.:)]|\s|$)|[a-z]\.\d)',re.I)


def first_label(mode,language=None,suffix=''):
    if language:return CHAPTER_LABELS[language]+' %1'+suffix
    return '第%1章' if mode=='chapter' else '%1'


def list_levels(parts):
    """Read actual numbering, including per-instance overrides after a Word save."""
    if 'word/numbering.xml' not in parts:
        return {}
    nums=F.parse(parts['word/numbering.xml'])
    templates={a.get(W+'abstractNumId'):a for a in nums.findall(W+'abstractNum')}
    result={}
    for num in nums.findall(W+'num'):
        nid=num.get(W+'numId')
        master=templates.get(value(num,'abstractNumId'))
        if master is None:continue
        for lvl in [*master.findall(W+'lvl'), *num.findall(W+'lvlOverride/'+W+'lvl')]:
            result[(nid,lvl.get(W+'ilvl'))]=(value(lvl,'numFmt'),value(lvl,'lvlText'),value(master,'name'))
    return result

def add_list(parts,root,mode,language=None,suffix='',*,separate=False):
    from .native_refs import numbering_tree
    nums=numbering_tree(parts)
    name='word/numbering.xml'
    def next_id(tag):
        used=[int(n.get(W+tag+'Id')) for n in nums.findall(W+tag)]
        if len(used)!=len(set(used)):raise ValueError('列表含重复 ID')
        if tag=='num':
            pools=[root]+[F.parse(b) for k,b in parts.items() if re.fullmatch(r'word/(styles|footnotes|endnotes|header\d+|footer\d+)\.xml',k)]
            for tree in pools:
                used.extend(int(e.get(W+'val')) for e in tree.iter(W+'numId') if e.get(W+'val','').isdecimal())
        return max(used+[0])+1
    aid,nid=next_id('abstractNum'),next_id('num')
    abstract=new('abstractNum',abstractNumId=aid)
    attr={':':'Colon','.':'Period'}.get(suffix,'') if separate else ''
    abstract.extend([new('nsid',val=uuid.uuid4().hex[:8].upper()),new('multiLevelType',val='hybridMultilevel'),
                     new('name',val='WordSkillHeading'+str(aid)+attr)])
    # Provide nine explicit levels. Word can silently replace levels following
    # an explicit lvlRestart by numFmt=none. OOXML defaults already restart
    # each child on the preceding level. Assign numPr directly to headings.
    for idx in range(9):
        lvl=new('lvl',ilvl=idx)
        label=first_label(mode,language,'' if separate else suffix) if not idx else '.'.join('%'+str(n+1) for n in range(idx+1))
        lvl.extend([new('start',val=1),new('numFmt',val='decimal')])
        lvl.extend([new('suff',val='nothing' if separate and not idx else 'space'),new('lvlText',val=label),new('lvlJc',val='left')])
        pr=new('pPr');pr.append(new('ind',left=0,firstLine=0));lvl.append(pr)
        abstract.append(lvl)
    nums.insert(next((i for i,a in enumerate(nums) if a.tag in (W+'num',W+'numIdMacAtCleanup')),len(nums)),abstract)
    ins=new('num',numId=nid);ins.append(new('abstractNumId',val=aid))
    nums.insert(next((i for i,a in enumerate(nums) if a.tag==W+'numIdMacAtCleanup'),len(nums)),ins)
    parts[name]=F.xml(nums)
    return nid

def heading_styles(parts):
    if 'word/styles.xml' not in parts:raise ValueError('绑定内置标题需先有样式部件')
    root=F.parse(parts['word/styles.xml'])
    styles={s.get(W+'styleId'):s for s in root.findall(W+'style')}
    ids=[]
    for n in range(1,10):
        sid=next((k for k,s in styles.items() if F.key(value(s,'name')) in ('heading'+str(n),'标题'+str(n))
                  and s.get(W+'type')=='paragraph'),None)
        if not sid:
            sid='Heading'+str(n)
            while sid in styles:sid+='T'
            st=new('style',type='paragraph',styleId=sid)
            st.extend([new('name',val='heading '+str(n)),new('qFormat')])
            make(make(st,'pPr'),'outlineLvl',val=n-1)
            root.append(st)
        ids.append(sid)
    parts['word/styles.xml']=F.xml(root)
    return ids

def run(parts,root,rows,options,emit,*,dynamic_chapters=(),linked_numbers=False):
    apply=options.get('apply') is True
    styles=settings(parts)
    mode=options.get('mode')
    language=options.get('language')
    suffix=options.get('suffix','')
    if not mode:
        # Infer the display convention for inspection only.
        first=next((raw(p).strip() for _,p,r,_ in rows if r=='h1'),'')
        mode='chapter' if first.startswith('第') else 'decimal'
        prefix=CHAPTER_PREFIX.match(first)
        if prefix:
            mode='chapter'
            language=next(k for k,v in CHAPTER_LABELS.items() if v.casefold()==prefix[1].casefold())
            suffix=prefix[3]
    display=first_label(mode,language,suffix)
    separate=bool(linked_numbers and language and suffix and dynamic_chapters)
    counters=[0]*9
    seen=set(); prev=0; records=[]; blocked=False
    listed=[]; manual=[]
    for i,p,role,_ in rows:
        if role=='back':break
        if not re.fullmatch(r'h[1-9]',role):continue
        n=int(role[1]); original=raw(p)
        if n>prev+1:
            issue(emit,'numbering.level',i,p,'层级 '+str(n),'前一层级不低于 '+str(n-1),'待复核','缺父级，不自动虚构标题')
            blocked=True
        prev=n
        counters[n-1]+=1
        counters[n:]=[0]*(9-n)
        expected='.'.join(map(str,counters[:n]))
        if n==1:expected=display.replace('%1',expected)
        if n==1 and language:
            m=CHAPTER_PREFIX.match(original)
            if m and (m[1].casefold()!=CHAPTER_LABELS[language].casefold() or m[3]!=suffix):
                m=None
        else:
            m=(CHAPTER if n==1 else LEVEL).match(original)
        old=m.group().strip() if m else ''
        title=original[m.end():].strip() if m else original.strip()
        native=list_info(p,styles)
        if native:
            listed.append((i,p,native,n))
            if m:issue(emit,'numbering.double',i,p,old,'单套编号','待复核','列表与手打号并存')
            continue
        manual.append(i)
        chunk=simple_prefix(p,m.end()) if m else []
        if m and m.re is not CHAPTER_PREFIX and QUANTITY.match(title):
            issue(emit,'numbering.measure',i,p,original[:42],'确认是标题而非正文数量','待复核','疑似金额或度量，整组保留')
            blocked=True
        if n==1 and m and m[2] and len(m[2])>3:
            issue(emit,'numbering.ambiguous',i,p,original[:42],'核实年度或编号','待复核','疑似年份，整组保留')
            blocked=True
        if (not title or (m and not chunk) or any(next(p.iter(W+t),None) is not None for t in
                ('sdt','fldSimple','fldChar','drawing','object','hyperlink','ins','del','txbxContent')) or
                (not m and not (options.get('include_unnumbered') is True and
                                not MANUAL_PREFIX.match(original.lstrip())))):
            issue(emit,'numbering.protected',i,p,original[:42],expected,'待复核','无既定编号、复杂结构或不明确标题，整组不转换')
            blocked=True
        if m and m.re is CHAPTER_PREFIX:
            normalized=display.replace('%1',m[2])
        else:
            normalized=((('第'+str(chinese_num(m[1]))+'章') if m[1] else str(int(m[2]))) if n==1 else m[1].replace('．','.')) if m else ''
        reason='重号' if normalized and normalized in seen else '跳号或父编号不符' if normalized!=expected else '手动编号'
        if normalized:seen.add(normalized)
        records.append((i,p,n,m,old,title,expected,reason,chunk))
    if listed:
        ids={x[2][0] for x in listed}
        levels=list_levels(parts)
        for i,p,(nid,lvl),n in listed:
            form,pattern,name=levels.get((nid,lvl),('','',''))
            expected=display if n==1 else '.'.join('%'+str(j) for j in range(1,n+1))
            known_label=('mode' not in options and n==1 and pattern in
                         {'第%1章','%1',*(first_label('chapter',lang,end) for lang in CHAPTER_LABELS for end in ('',':','.'))})
            # Check both halves of a portable label. Treat a deleted colon
            # as a mismatch even when the numeric list still looks valid.
            split=re.fullmatch(r'WordSkillHeading[0-9]+(Colon|Period)',name or '')
            bad_suffix=False
            if split and n==1:
                punct=':' if split[1]=='Colon' else '.'
                bad_suffix=not raw(p).startswith(punct+' ')
                pattern=(pattern or '')+punct
                if 'mode' not in options:
                    known_label=pattern in {first_label('chapter',lang,punct) for lang in CHAPTER_LABELS}
            hidden=(form in ('','none','bullet') or '%'+str(n) not in pattern)
            mismatch=(hidden or bad_suffix or lvl!=str(n-1) or len(ids)>1 or bool(manual) or
                      (('mode' in options or name.startswith('WordSkillHeading')) and (form!='decimal' or (pattern!=expected and not known_label))))
            issue(emit,'numbering.native',i,p,'列表 '+nid+' 模式 '+(pattern or '空')+' 格式 '+(form or '未知'),
                  '同一多级列表第'+str(n)+'级','待复核' if mismatch else '通过',
                  '显示编号缺失或定义无效，查重开后的列表' if hidden else '核对 Word 中实际显示的章号，保留既有列表')
        blocked=True
    if not listed and not records:
        emit('numbering','正文','未识别标题','依据稿件分级','未适用')
        return
    if apply and not blocked:
        if dynamic_chapters and not options.get('bind_heading'):
            for i,p,*_ in records:
                sid=value(find(p,'pPr'),'pStyle')
                if i in dynamic_chapters and F.key(value(styles.get(sid),'name')) not in ('heading1','标题1'):
                    raise ValueError(f'段 {i} 自定义章标题转自动编号后，联动页眉、题注或公式将失去章号。'
                                     '请保留手打章号，或确认可更换标题样式后设置 bind_heading=true')
        ids=heading_styles(parts) if options.get('bind_heading') else None
        nid=add_list(parts,root,mode,language,suffix,separate=separate)
    for i,p,n,m,old,title,expected,reason,chunk in records:
        state='通过' if reason=='手动编号' else '待复核'
        if apply and not blocked:
            if m:
                prefix=[literal(suffix+' ',chunk[0])] if n==1 and separate else []
                replace(chunk,[(0,m.end(),prefix)])
            elif n==1 and separate:
                first=next(p.iter(W+'r'),None)
                if first is None or first.getparent() is not p:
                    raise ValueError('可移植章号需要普通标题文字 / Expected plain heading text')
                first.addprevious(literal(suffix+' ',first))
            pr=make(p,'pPr')
            if ids:make(pr,'pStyle',val=ids[n-1])
            num=make(pr,'numPr');num.clear()
            num.extend([new('ilvl',val=n-1),new('numId',val=nid)])
            make(pr,'outlineLvl',val=n-1)
            state='已修复'
        issue(emit,'numbering.sequence',i,p,old or '无手打号',expected,state,
              reason+('，已转换为 Word 多级列表' if state=='已修复' else '，保留原文'),title)
