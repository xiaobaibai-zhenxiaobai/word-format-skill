"""Safe conversion of confirmed figure/table numbers and unambiguous references."""
import re
from collections import defaultdict
from ..conventions import TABLE_LABEL, FIG_LABEL, continuation
from .field_utils import (W,M,F,find,make,txt,raw,Sequence,issue,simple_prefix,replace,
                         bind_refs,inspect_links,instr,literal,exemplars)

NUMBER=r'(?P<number>(?P<chapter>[0-9]+)\s*[-.－．]\s*(?P<seq>[0-9]+))(?!\d|[-.．－]\d)'
FOREIGN=r'\b(?:'+FIG_LABEL+'|'+TABLE_LABEL+r')(?=\s)'
PREFIX=r'(?P<label>图|表|'+FOREIGN+r')\s*'
LABEL=re.compile(r'^\s*'+PREFIX+NUMBER+r'(?=\s|[：:、.]|$)',re.I)
# A bare sequence and a chapter/sequence pair are separate namespaces.
# Never take a shorter match from a range, appendix or multi-level label.
REF=re.compile(PREFIX+r'(?P<number>(?:(?P<chapter>[0-9]{1,12})\s*[-.－．]\s*)?'
               r'(?P<seq>[0-9]{1,12}))(?![0-9A-Za-z_]|[\s]*[-.．－–—/][\s]*\d)',re.I)
BASIC=re.compile(r'^\s*(图|表|'+FOREIGN+r')\s*(\d+)(?=\s|[：:、]|$)',re.I)
def kind(label):return 'Table' if label=='表' or re.fullmatch(TABLE_LABEL,label,re.I) else 'Fig'

# Never rewrite dates, money and measurements. Allowlist contextual cues
# instead of treating an arbitrary noun ending with "表" as a reference.
UNIT=re.compile(r'^(?:[%％‰°℃℉]|[万千百亿十兆]*[美港欧日澳加新台韩]?元|人民币|美元|英镑|'
                r'年|月|日|天|周|季度?|星期|小时|时|分钟?|秒|倍|成|折|个百分点|'
                r'人|个|台|件|笔|份|家|本|次|项|页|期|批|种|套|包|箱|支|只|'
                r'公里|厘米|毫米|分米|千米|平方米|立方米|米|公斤|千克|毫克|克|吨|毫升|升|'
                r'(?:kg|km|cm|mm|mg|ml|mb|gb|kb|m|g|s|h|V|W|Pa|RMB|CNY|USD)(?![a-zA-Z]))',re.I)
INTRO=re.compile(r'(?:见|如|由|参阅|参照|参考|详阅|查看|查阅|根据|据|依据|观察|结合|'
                 r'列于|列在|在|于|与|及|和|从|对照|比较|对比|对|按照|按|附|如下|'
                 r'[，。！？、：；,;:（(【《“”])$')

GROUP=re.compile(r'^\s*(?:[、,，/～~–—]|至|到|及|与|和|\b(?:and|to|through|or|und|bis|et|au|y|a|e)\b)\s*[0-9]',re.I)

def context_check(left,right,mark,explicit):
    if GROUP.match(right):
        return '并列或范围编号无法逐个确认'
    if re.match(r'^(?:[0-9A-Za-z_]|\s*[-.．－–—/]\s*\d)',right):
        return '编号跨越受保护的文字边界'
    left=left.rstrip();right=right.lstrip()
    if UNIT.match(right):
        return '编号后接日期、数量或计量单位'
    if explicit:return ''
    if not left or INTRO.search(left) or re.search(r'\b(?:see|as in|in|from|and|of|to|shown in|siehe|vgl\.|voir|ver|vedi)$',left,re.I):return ''
    if re.match(r'^(?:所示|所列|中所|可见|表明|显示|给出|列示|列出|说明|展示|揭示)',right):return ''
    return '语境可能是报表名称或正文数值，需明确指向'

def convertible(p,typ):
    text=raw(p)
    m=LABEL.match(text) or BASIC.match(text)
    if not m or kind(m.group('label' if m.re==LABEL else 1))!=typ:return False
    end=m.end('number' if m.re==LABEL else 2)
    if re.match(r'^(?:[亿万千百]*[美港日欧]?元|人民币|月份|个百分点|公斤|千克)',text[end:].lstrip()):return False
    return bool(exemplars(simple_prefix(p,end),m) and not any(next(p.iter(W+t),None) is not None
        for t in ('sdt','ins','del','fldSimple','fldChar','txbxContent','br','cr')))

def neighbors(p,typ):
    def match(q):
        if q is None:return False
        if typ=='Table':return q.tag==W+'tbl'
        return q.tag==W+'p' and any(next(q.iter(W+t),None) is not None for t in ('drawing','pict','object'))
    up,down=p.getprevious(),p.getnext()
    if typ=='Table':return match(down),up if match(up) else None
    return match(up),down if match(down) else None

def safe_move(p,typ,obj,roles):
    if obj is None:return False
    adjacent=obj.getprevious() if typ=='Table' else obj.getnext()
    if roles.get(adjacent) in ('figure','table'):return False
    # Only reorder explicitly approved, plain, adjacent objects in one section.
    blocklist=('sectPr','bookmarkStart','bookmarkEnd','sdt','hyperlink','br','ins','del',
               'fldChar','fldSimple','commentRangeStart','commentRangeEnd','pageBreakBefore')
    if any(next(node.iter(W+t),None) is not None for t in blocklist for node in (p,obj)):return False
    if any(E.tag.endswith('}anchor') for E in obj.iter() if isinstance(E.tag,str)):return False
    if typ=='Table':obj.addprevious(p)
    else:obj.addnext(p)
    return True

def run(parts,root,rows,options,emit):
    apply=options.get('apply') is True
    seq=Sequence(parts,root,options.get('separator','-'),fixed_chapters=options.get('fixed_chapters'))
    moving=options.get('move',[])
    roles={p:role for _,p,role,_ in rows}
    if (not isinstance(moving,list) or any(type(x)!=int for x in moving) or
            set(moving) - {i for i,p,r,_ in rows if r in ('figure','table')}):
        raise ValueError('move 只允许本稿图题或表题原始段号')
    old=defaultdict(list); targets={}; labels=[]
    native=set(); count=0
    blocked=set(); chapter=None
    for i,p,role,style in rows:
        if role=='h1':chapter=i
        elif role=='back':chapter=None
        if role not in ('figure','table') or continuation(raw(p).lstrip()):continue
        typ='Fig' if role=='figure' else 'Table'
        if re.search(r'\bSEQ\s+',instr(p),re.I):
            native.add(typ)
        if not convertible(p,typ):blocked.add((chapter,typ))
    chapter=None
    for i,p,role,style in rows:
        if role=='h1':chapter=i
        elif role=='back':chapter=None
        seq.boundary(p,role,i)
        if role not in ('figure','table') or continuation(raw(p).lstrip()):continue
        count+=1
        text=raw(p)
        typ='Fig' if role=='figure' else 'Table'
        label='图' if typ=='Fig' else '表'
        intended='图下' if typ=='Fig' else '表上'
        expected_pos,other=neighbors(p,typ)
        moved=False
        if apply and not expected_pos and i in moving:
            moved=safe_move(p,typ,other,roles)
            expected_pos,other=neighbors(p,typ)
        if expected_pos:
            if apply:
                make(make(p if typ=='Table' else p.getprevious(),'pPr'),'keepNext',val=1)
            issue(emit,'captions.position',i,p,'位置相反' if moved else intended,intended,'已修复' if moved else '通过')
        else:
            issue(emit,'captions.position',i,p,'位置相反' if other is not None else '相邻对象缺失',
                  intended,'待复核','确认图文关系和浮动锚点，保留原位置')
        if not seq.active:
            # Include unresolved labels in duplicate detection. A missing chapter
            # must never turn a second, equally numbered caption into a unique target.
            match=LABEL.match(text)
            if match:
                old[(typ,int(match['chapter']),int(match['seq']))].append(i)
                targets[i]=(typ,None,None)
            elif (single:=BASIC.match(text)):
                old[(typ,None,int(single[2]))].append(i)
                targets[i]=(typ,None,None)
            issue(emit,'captions.chapter',i,p,text[:36],'明确的章节归属','待复核',
                  '确认章标题并在 map.json 映射 h1，不能只凭题注推断章节')
            continue
        seq.counts[typ]+=1
        want=seq.separator.join(map(str,(seq.chapter,seq.counts[typ])))
        m=LABEL.match(text)
        single=BASIC.match(text) if not m else None
        if m:
            a,b=m.span('number')
            label_key=(typ,int(m['chapter']),int(m['seq']))
            old[label_key].append(i)
        elif single:
            a,b=single.span(2)
            old[(typ,None,int(single[2]))].append(i)
        else:
            issue(emit,'captions.pattern',i,p,text[:42],label+want,'待复核','保留无编号、附录或非标准题注')
            continue
        present=text[a:b]
        chunk=simple_prefix(p,b)
        already=re.search(r'\bSEQ\s+',instr(p),re.I)
        bookmark=None
        if already:
            seq.review_prefix(p,i,emit,'captions')
            found=[bm.get(W+'name','') for bm in p.iter(W+'bookmarkStart') if bm.get(W+'name','').startswith('Th'+typ)]
            if len(found)==1:bookmark=found[0]
            state='通过' if present==want else '待复核'
            reason='已有自动域，保留并核实刷新结果'
        elif (chapter,typ) in blocked or typ in native or not chunk:
            state='待复核';reason='本章同类题注含保护项或已有序列，整组保留以免 Word 刷新后重号'
        elif apply:
            bookmark,nodes=seq.number(typ,i,segments=exemplars(chunk,m or single))
            replace(chunk,[(a,b,nodes)])
            state='已修复';reason='章内 SEQ 编号和书签 '+bookmark
        else:
            state='待复核' if present!=want else '通过';reason='手打题注'
        labels.append((i,p,typ,present,want,state,reason,text[b:].strip()))
        targets[i]=(typ,want,bookmark)
    active=False
    for i,p,role,_ in rows:
        if role in ('h1','back'):active=role=='h1'
        if not active or role!='image':continue
        if (any(next(p.iter(W+t),None) is not None for t in ('drawing','pict'))
                and roles.get(p.getnext()) not in ('figure','image')):
            issue(emit,'captions.orphan',i,p,'独立图像后无图题','核对图题、组合图或装饰图')
    if not count:emit('captions','正文','无题注','按图表情况检查','未适用')
    repeats={pid for k,group in old.items() if len(group)>1 for pid in group}
    for i,p,typ,present,want,state,reason,anchor in labels:
        if i in repeats:
            reason='原题注重号，'+reason
            if state=='通过':state='待复核'
        elif present!=want:reason='题注跳号或章号不符，'+reason
        issue(emit,'captions.sequence',i,p,present,want,state,reason,anchor)
    bind_refs(rows,options,emit,REF,lambda m:kind(m['label']),targets,old,'captions',context_check,previous=seq.previous)
    inspect_links(root,rows,emit,'captions',('ThFig','ThTable'))
