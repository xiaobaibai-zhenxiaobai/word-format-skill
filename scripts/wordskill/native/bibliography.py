"""Bibliography diagnostics and opt-in fixes on the shared OOXML tree."""
import re
from . import native_refs as nr
from .native_refs import W, PREFIX, TOKEN, text, label, numbers, array_like, sections, val

KIND=re.compile(r'[\[［](EB|DB|CP|DS|J|M|D|C|P|S|N|R|A)(?:/(OL|CD|DK|MT))?[\]］]',re.I)
YEAR=re.compile(r'(?<!\d)[12]\d{3}(?!\d)')
LINK=re.compile(r'https?://|www\.|\bdoi\s*[:：]|\b10\.\d{4,9}/',re.I)
ENDMARK=re.compile(r'[。．]$')
HALFWIDTH=str.maketrans('。．，：；（）［］','..,:;()[]')
TYPE_NAMES={'J':'期刊','M':'专著','D':'学位论文','C':'会议文献','P':'专利',
    'S':'标准','N':'报纸','R':'报告','A':'析出文献','EB':'电子资源','DB':'数据库',
    'CP':'计算机程序','DS':'数据集'}

def inspect_entry(entry):
    """Identify candidate field omissions, not the truth or completeness of a record."""
    raw=PREFIX.sub('',entry).strip()
    marker=KIND.search(raw)
    if not marker:return '未分类',['文献类型或特殊体例']
    code=marker[1].upper()
    name=TYPE_NAMES[code]
    head=raw[:marker.start()].strip()
    tail=raw[marker.end():].translate(HALFWIDTH).strip('. ')
    online=(marker[2] or '').upper()=='OL' or code in ('EB','DB','DS','CP')
    meta=LINK.split(tail,maxsplit=1)[0]
    accessed=re.search(r'\[\s*\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\s*\]',meta)
    pub=meta[:accessed.start()] if accessed else meta
    issues=[]
    if not re.search(r'\w.*?[。．.]\s*[\w“《]',head):
        issues.append('责任者及题名分隔')
    if not YEAR.search(pub):issues.append('出版或发布年')
    if code=='J':
        if not re.search(r'[^\s,.\d-].*?[,.\s]+\d{4}',pub):issues.append('刊名')
        if not re.search(r'\d{4}[,. ]+\s*(?:vol\.?\s*)?(?:\d+|\(\d+\))',pub,re.I):issues.append('卷或期')
        if not re.search(r'(?:[:]|pp?\.)\s*[a-zA-Z]?\d+',pub,re.I):issues.append('页码或文章号')
    elif code in ('M','D','R','C','A'):
        if not re.search(r'[^,\s:]+\s*:\s*[^\s,.\d:][^,]*',pub):
            issues.append('授予地及单位' if code=='D' else '出版地及出版机构')
        if code in ('C','A') and not re.search(r'//|(?:会议|论文集|[Pp]roceedings)',pub):issues.append('会议或来源文集')
    elif code=='S' and not re.search(r'[A-Z]{1,8}(?:/[A-Z])?\s*[\d.]+[-—]\d{4}',raw,re.I):
        issues.append('标准号')
    elif code=='P' and not re.search(r'(?:[A-Z]{2})?\d{5,}',raw):issues.append('专利号')
    elif code=='N' and not re.search(r'\d{4}[-/.]\d{1,2}[-/.]\d{1,2}\s*\(.+?\)',pub):
        issues.append('出版日期及版次')
    if online:
        if not accessed:issues.append('引用日期')
        if not LINK.search(raw):issues.append('访问路径或 DOI')
    return name,issues

def punctuation(s,terminal,ascii_marks):
    # Protect title punctuation, dates and addresses; normalize only reliable separators.
    n=len(s.rstrip())
    if not n:return s
    t=s[:n];rest=s[n:]
    marker=KIND.search(t)
    link=LINK.search(t)
    if ascii_marks and marker and (not link or marker.end()<link.start()):
        tail_end=link.start() if link else len(t)
        prefix=t[:marker.start()]
        # Only an unambiguous author/title separator is eligible in the head.
        if len(re.findall(r'[。．.]',prefix))==1:
            prefix=re.sub(r'[。．]','.',prefix,count=1)
        t=prefix+t[marker.start():tail_end].translate(HALFWIDTH)+t[tail_end:]
    if terminal and not t.endswith('.'):
        if ENDMARK.search(t):t=t[:-1]+'.'
        elif not link and not t.endswith(('，',',',':','：','；',';','…')):t+='.'
    return t+rest

def patch_text(p,new):
    """All corrections are one-to-one substitutions, plus at most one appended dot."""
    nodes=[x for x in p.iter(W+'t') if x.text]
    old=text(p);offset=0
    if len(new)==len(old)+1:
        # Keep any trailing spaces in their original runs.
        pos=len(old.rstrip())
        for x in nodes:
            size=len(x.text)
            if offset<pos<=offset+size:
                x.text=new[offset:offset+size+1];offset+=size+1
            else:
                x.text=new[offset:offset+size];offset+=size
    else:
        for x in nodes:
            size=len(x.text);x.text=new[offset:offset+size];offset+=size
    nr.must(text(p)==new,'著录标点写回失败')

def run(parts,root,rows,options,emit):
    """Rows retain original paragraph numbers even after Word layout added spacer paragraphs."""
    opts=options or {}
    if not isinstance(opts,dict):raise ValueError('bibliography 应为对象')
    known={'apply','punctuation','ascii','native','order','paragraphs','spans','exclude_spans','style'}
    if set(opts)-known:raise ValueError('未知文献选项 '+str(sorted(set(opts)-known)))
    apply=opts.get('apply') is True
    ids={p:i for i,p,_,_ in rows}
    records=list(sections(root))
    raw=[(ids.get(p,i),p) for zone,i,p in records if zone=='refs']
    approved={p for _,p,role,_ in rows if role=='ref'}
    if apply and any(p not in approved for _,p in raw):
        emit('BIB.SCOPE','文后条目','部分条目未映射为 ref','先确认文献范围','待复核','本次保留书目及引文')
        apply=False
    if nr.plugin(root):
        emit('BIB.PLUGIN','文档','检测到插件域','保留原工具链接','待复核','由原插件刷新，未修改文献或引文。')
        return
    if not raw:
        emit('BIB.LIST','文末','未识别文献条目','核对是否要求文献列表','待复核')
        return
    blocked=any(next(root.iter(W+tag),None) is not None for tag in
                ('ins','del','moveFrom','moveTo','altChunk','pPrChange','rPrChange','sectPrChange'))
    if 'word/settings.xml' in parts:
        settings=nr.parse(parts['word/settings.xml'])
        blocked|=any(settings.find(W+x) is not None for x in ('documentProtection','trackRevisions'))
    if blocked:
        emit('BIB.LOCK','文档','修订或保护','不变更受保护内容','待复核')
        apply=False
    ordinary=True;order=[];clean=[];duplicates=[];ambiguous=[]
    for j,(pid,p) in enumerate(raw,1):
        item=text(p);prefix=PREFIX.match(item)
        automatic=bool(label(p))
        if automatic or not prefix:ordinary=False
        number=int(prefix[1]) if prefix else j
        where='文献 '+str(number)+'（段 '+str(pid)+'）'
        tag=dict(pid=pid,anchor=PREFIX.sub('',item).strip()[:22])
        if not prefix and not automatic:
            emit('BIB.ENTRY',where,'非单段条目或其他列表','核实序号及行界','待复核',**tag)
            continue
        order.append(number)
        if opts.get('style')=='numeric':
            duplicates.append(PREFIX.sub('',item).strip())
            continue
        candidate=punctuation(item,True,True)
        desired=punctuation(item,opts.get('punctuation') is True,opts.get('ascii') is True)
        if not automatic and prefix and apply and desired!=item and all(
                c.tag==W+'pPr' or nr.plain(c) for c in p):
            patch_text(p,desired)
            emit('BIB.PUNCT',where,item.strip(),desired.strip(),'已修复','仅替换已确认的著录分隔符或末句点。',**tag)
        present=text(p)
        if present!=candidate or not present.rstrip().endswith('.'):
            emit('BIB.STOP',where,present.strip(),candidate.strip() if present!=candidate else '核对末尾英文句点',
                 '待复核','自动编号、链接、复杂对象及未授权的标点保持原样。',**tag)
        typ,issues=inspect_entry(present)
        if issues:
            emit('BIB.FIELDS',where,typ,'核对'+'、'.join(issues),'待复核','字段形态不足，未猜填元数据。',**tag)
        else:clean.append(number)
        duplicates.append(PREFIX.sub('',present).strip())
    if clean:
        emit('BIB.SHAPE','文后条目',str(len(clean))+' 条','按文献类型核对字段形态','通过','题录真实性及原文支持需另核。')
    if len(set(duplicates))!=len(duplicates):
        emit('BIB.DUP','文后条目','存在相同条目','核对实际来源后去重','待复核')
    if len(order)!=len(raw) or not ordinary:
        if all(label(p) for _,p in raw):
            verify_links(parts,root,emit)
        else:
            emit('BIB.MODE','文后条目','混合体例或跨段','明确每条著录边界','待复核')
        return
    seen=[];spans=opts.get('spans',{});exclude=opts.get('exclude_spans',{})
    try:
        precise=nr.normalize_selection([],spans) if spans else {}
        ignored=nr.normalize_selection([],exclude) if exclude else {}
    except ValueError as e:
        emit('BIB.GUARD','引文选区',str(e),'核对所有区间的段号和原文','待复核')
        return
    for zone,i,p in records:
        if zone!='body':continue
        t=text(p);pid=ids.get(p,i)
        for m in TOKEN.finditer(t):
            key=(m.start(),m.end(),m[0])
            if key in ignored.get(pid,set()):continue
            if array_like(t,m.start()) and key not in precise.get(pid,set()):
                ambiguous.append(str(ids.get(p,i)))
                continue
            try:seen.extend(numbers(m[1]))
            except ValueError:emit('BIB.RANGE','段 '+str(ids.get(p,i)),m[0],'核对引用范围','待复核',pid=ids.get(p,i))
    if ambiguous:
        emit('BIB.AMBIG','段 '+'、'.join(dict.fromkeys(ambiguous)),'字母或数字紧邻方括号','核对数组与英文引文',
             '待复核','整段模式跳过疑似数组，明确引文可指定字符选区。')
    first=list(dict.fromkeys(seen))
    if apply and opts.get('native') is True:
        chosen=opts.get('paragraphs',[])
        try:
            selected=nr.normalize_selection(chosen,spans)
            valid={i for i,_,role,_ in rows if role in ('body','inline')}
            nr.must(set(selected)<=valid,'授权引文段落须为正文或行内对象段')
            _,mapping=nr.convert_tree(parts,root,chosen,spans=spans,order=opts.get('order','keep'),ids=ids,exclude_spans=exclude)
        except ValueError as ex:
            emit('BIB.GUARD','引文转换',str(ex),'位置明确、引用完整、域可保护','待复核','未改动引用或书目顺序。')
        else:
            emit('BIB.REF','参考文献及正文',str(len(mapping))+' 条手动文献','Word 自动编号、书签和 REF 域','已修复',
                 '旧号→新号 '+'、'.join(str(k)+'→'+str(v) for k,v in mapping.items())+'。定稿须执行增删联动测试。')
            verify_links(parts,root,emit)
            if opts.get('order')=='first' or first==order:return
    if order!=list(range(1,len(raw)+1)) or first!=order:
        missing=sorted(set(seen)-set(order));orphans=sorted(set(order)-set(seen))
        emit('BIB.ORDER','引文与文后列表','首次出现 '+str(first),'按首次引用连续编号','待复核',
             '文后缺项 '+str(missing)+'，未见正文引用 '+str(orphans)+'。含英文作者或附注时逐项确认。')
    elif order:
        emit('BIB.ORDER','引文与文后列表',str(len(order))+' 条手动编号','首引顺序一致','通过','静态编号不保证增删联动。')



def verify_links(parts,root,emit):
    from .ref_audit import scan_tree
    from .numbering import list_levels
    scan=scan_tree(parts,root)
    levels=list_levels(parts)
    issues=scan['mapping']+scan['native']
    for zone,i,p in sections(root):
        if zone!='refs':continue
        pr=p.find(W+'pPr/'+W+'numPr')
        num=val(pr.find(W+'numId')) if pr is not None else ''
        if levels.get((num,'0'),())[:2]!=('decimal','[%1]'):
            issues.append(f'段 {i} 列表编号模式不匹配')
    if not scan['fields']:issues.append('正文无可核对的 REF 域')
    emit('BIB.LIVE','文后条目及正文','、'.join(issues) if issues else str(len(scan['fields']))+' 个引文域',
         '编号、书签、REF 目标、跳转开关及上标','待复核' if issues else '通过','结构校验。增删联动和跳转需在 Word 中复测。')
