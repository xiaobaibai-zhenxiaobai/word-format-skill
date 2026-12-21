"""Native Word numeric references. Only approved plain spans are changed.
No implied network or semantic verification. Use audit on the final Word file.
"""
import hashlib, re, uuid
from .xmlops import parse
from ..conventions import REFERENCE_HEADINGS
from copy import deepcopy
from lxml import etree as E

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
SPACE='{http://www.w3.org/XML/1998/namespace}space'
TOKEN=re.compile(r'[\[［](\d+(?:\s*[,，、\-–—~～]\s*\d+)*)[\]］]')
PREFIX=re.compile(r'^\s*[\[［](\d+)[\]］][ \u3000]*')
REF=re.compile(r'^\s*REF\s+"?([a-zA-Z_]\w*)',re.I)
def must(ok,message):
    if not ok: raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
def xml(n):return E.tostring(n,encoding='UTF-8',xml_declaration=True,standalone=True)
def node(tag,**values):return E.Element(W+tag,{W+k:str(v) for k,v in values.items()})
def val(n):return n.get(W+'val','') if n is not None else ''
def text(p):return ''.join(x.text or '' for x in p.iter(W+'t'))
def numbers(token):
    out=[]
    for group in re.split('[,，、]',token):
        ns=list(map(int,re.findall(r'\d+',group)))
        must(1<=len(ns)<=2 and 0<ns[0]<=ns[-1]<ns[0]+500,'歧义引文 '+token)
        out.extend(range(ns[0],ns[-1]+1))
    return out
def sections(doc):
    zone='body'
    for i,p in enumerate(doc.find(W+'body').findall(W+'p'),1):
        s=re.sub(r'\s+','',''.join(t.text or '' for r in p.findall(W+'r') for t in r.findall(W+'t'))).lower()
        if s.strip('：:') in REFERENCE_HEADINGS and not list(p.iter(W+'instrText')):
            zone='refs';continue
        if zone=='refs' and (re.match(r'^(附录|致谢|谢辞|译文|外文资料原文|appendix|acknowledg|anhang|annexe|appendice|apéndice|danksagung|remerciements)',s) or s.startswith(('其他成果','附查重报告'))):zone='tail'
        if s or text(p).strip() or any(REF.match(x.text or '') for x in p.iter(W+'instrText')):yield zone,i,p
def label(p):
    return [x.get(W+'name') for x in p.iter(W+'bookmarkStart') if x.get(W+'name','').startswith('Bib_')]
REL='{http://schemas.openxmlformats.org/package/2006/relationships}'
CT='{http://schemas.openxmlformats.org/package/2006/content-types}'
NUMTYPE='application/vnd.openxmlformats-officedocument.wordprocessingml.numbering+xml'
NUMREL=R[1:-1]+'/numbering'

def numbering_tree(parts):
    """Create a numbering part only if unambiguous. Never duplicate another list or relation."""
    relpath='word/_rels/document.xml.rels'
    typath='[Content_Types].xml'
    must(typath in parts,'缺少部件类型清单')
    links=parse(parts[relpath]) if relpath in parts else E.Element(REL+'Relationships',nsmap={None:REL[1:-1]})
    types=parse(parts[typath])
    must(links.tag==REL+'Relationships' and types.tag==CT+'Types','编号关系或类型清单结构异常')
    existing=[r for r in links if r.get('Type','').endswith('/numbering')]
    targets=('numbering.xml','/word/numbering.xml','./numbering.xml')
    for r in links:
        if r.get('Target') in targets:must(r in existing,'编号路径已被其他关系使用')
    overrides=[c for c in types if c.get('PartName')=='/word/numbering.xml']
    if 'word/numbering.xml' in parts:
        must(len(existing)==1 and existing[0].get('Type')==NUMREL and existing[0].get('Target') in targets
             and existing[0].get('TargetMode','Internal')=='Internal','编号关系缺失、重复或指向非标准部件')
        must(len(overrides)==1 and overrides[0].get('ContentType')==NUMTYPE,'编号部件类型声明异常')
        elem=parse(parts['word/numbering.xml'])
        must(elem.tag==W+'numbering','编号部件根元素异常')
        return elem
    must(not existing and not overrides,'缺失编号部件却残留关系或类型声明，需先恢复原列表')
    used={r.get('Id') for r in links}
    n=1
    while 'rId'+str(n) in used:n+=1
    E.SubElement(links,REL+'Relationship',Id='rId'+str(n),Type=NUMREL,Target='numbering.xml')
    E.SubElement(types,CT+'Override',PartName='/word/numbering.xml',ContentType=NUMTYPE)
    parts[relpath]=xml(links)
    parts[typath]=xml(types)
    return E.Element(W+'numbering',nsmap={'w':W[1:-1]})

def add_numbering(parts,doc=None):
    root=numbering_tree(parts)
    def new(tag,key):
        taken=[int(x.get(W+key)) for x in root.findall(W+tag)]
        must(len(set(taken))==len(taken),'编号部件含重复 ID')
        if tag=='num':
            # Do not activate dangling numPr definitions in a document that had no numbering part.
            pools=[doc] if doc is not None else []
            pools.extend(parse(parts[k]) for k in parts if k=='word/styles.xml' or
                         re.fullmatch(r'word/(?:header\d+|footer\d+|endnotes|footnotes)\.xml',k))
            for node0 in pools:
                taken.extend(int(val(x)) for x in node0.iter(W+'numId') if val(x).isdecimal())
        return 1+max(taken+[0])
    aid=new('abstractNum','abstractNumId');nid=new('num','numId')
    a=node('abstractNum',abstractNumId=aid);a.append(node('nsid',val=uuid.uuid4().hex[:8].upper()))
    a.append(node('multiLevelType',val='singleLevel'))
    lvl=node('lvl',ilvl=0);a.append(lvl)
    for name,v in [('start','1'),('numFmt','decimal'),('suff','space'),('lvlText','[%1]'),('lvlJc','left')]:lvl.append(node(name,val=v))
    root.insert(next((i for i,x in enumerate(root) if x.tag in (W+'num',W+'numIdMacAtCleanup')),len(root)),a)
    num=node('num',numId=nid);num.append(node('abstractNumId',val=aid))
    last=root.find(W+'numIdMacAtCleanup')
    if last is not None:last.addprevious(num)
    else:root.append(num)
    parts['word/numbering.xml']=xml(root);return nid
def mark(p,nid,ident,key):
    pr=p.find(W+'pPr')
    if pr is None:pr=node('pPr');p.insert(0,pr)
    must(pr.find(W+'numPr') is None,'不覆盖已有列表')
    np=node('numPr');np.extend([node('ilvl',val=0),node('numId',val=nid)])
    i=next((j for j,c in enumerate(pr) if c.tag not in [W+x for x in ('pStyle','keepNext','keepLines','pageBreakBefore','framePr','widowControl')]),len(pr))
    pr.insert(i,np)
    # Keep both bookmark boundaries inside the entry. Word can otherwise grow
    # the bookmark around a new paragraph inserted immediately before it.
    target=next((x for x in p.findall(W+'hyperlink') if text(x)),None)
    if target is None or target is p[1]:
        target=None;offset=0;end=len(text(p))
        for r in list(p):
            s=text(r)
            if plain(r) and s:
                a=0 if offset else 1
                b=len(s) if offset+len(s)<end else len(s)-1
                if a<b:
                    if a:r.addprevious(literal(r,s[:a]))
                    target=literal(r,s[a:b]);r.addprevious(target)
                    if b<len(s):r.addprevious(literal(r,s[b:]))
                    p.remove(r)
                    break
            offset+=len(s)
        must(target is not None,'无法在条目内安全锚定书签')
    target.addprevious(node('bookmarkStart',id=ident,name=key))
    target.addnext(node('bookmarkEnd',id=ident))
def plain(r):
    return r.tag==W+'r' and all(x.tag in (W+'rPr',W+'t',W+'lastRenderedPageBreak') for x in r)
def literal(r,part):
    a=deepcopy(r)
    for ch in list(a):
        if ch.tag!=W+'rPr':a.remove(ch)
    t=node('t');t.text=part;t.set(SPACE,'preserve');a.append(t);return a
def field(r,key,n):
    for item in ('begin','instr','separate','val','end'):
        a=literal(r,'');t=a.find(W+'t');a.remove(t)
        pr=a.find(W+'rPr')
        if pr is None:pr=node('rPr');a.insert(0,pr)
        for x in pr.findall(W+'vertAlign'):pr.remove(x)
        pr.append(node('vertAlign',val='superscript'))
        if item=='instr':
            instr=node('instrText');instr.set(SPACE,'preserve')
            instr.text=' REF '+key+r' \n \h \* CHARFORMAT ';a.append(instr)
        elif item=='val':t.text='['+str(n)+']';a.append(t)
        else:a.append(node('fldChar',fldCharType=item))
        yield a
def array_like(s,start):
    """Ambiguous trailing digits, Latin identifiers and chained indexing need spans."""
    left=s[:start]
    while left.endswith((']', '］')):
        match=re.search(r'[\[［]\d+[\]］]$',left)
        if not match:break
        left=left[:match.start()]
    return bool(left and re.search(r'[a-zA-Z0-9_]',left[-1]))

def clear_index(s,m):
    """Only unambiguous single-letter array notation may survive a changed numbering order."""
    if not m[1].isdecimal():return False
    left=s[:m.start()]
    return bool(re.search(r'(?:^|数组|下标|矩阵|变量|索引|代码|[=+*/{(,;:])\s*[A-Za-z](?:[\[［]\d+[\]］])*$',left))

def plugin(root):
    codes=''.join(x.text or '' for x in root.iter(W+'instrText'))
    return bool(re.search(r'\b(?:ADDIN|CITATION|BIBLIOGRAPHY|ZOTERO|EN\.CITE|NOTEEXPRESS)\b',codes,re.I)
                or any(re.search(r'ADDIN|CITATION|BIBLIOGRAPHY|ZOTERO|EN\.CITE|NOTEEXPRESS',
                                 x.get(W+'instr',''),re.I) for x in root.iter(W+'fldSimple')))

def normalize_selection(approved,spans):
    must(isinstance(approved,(list,set,tuple)) and all(type(x)==int and x>0 for x in approved)
         and len(set(approved))==len(approved),'段落号应为不重复的正整数')
    result={n:None for n in approved}
    must(spans is None or isinstance(spans,dict),'spans 应为段号映射')
    for key,selections in (spans or {}).items():
        must((type(key)==int or isinstance(key,str)) and re.fullmatch('[1-9][0-9]*',str(key))
             and int(key) not in result,'精确段号无效或重复')
        must(isinstance(selections,list) and selections,'缺少引文区间')
        end=0
        for span in selections:
            must(isinstance(span,(list,tuple)) and len(span)==3 and all(type(k)==int for k in span[:2])
                 and end<=span[0]<span[1] and isinstance(span[2],str) and TOKEN.fullmatch(span[2]),
                 '区间须按位置排序，格式为起点、终点、原引文')
            end=span[1]
        result[int(key)]={(a,b,s) for a,b,s in selections}
    must(result,'未指定引文位置')
    return result

def editable_groups(p):
    """Map visible w:t offsets to adjacent ordinary runs outside fields."""
    pos=0;group=[];depth=0
    for child in p:
        s=text(child)
        safe=not any(child.find(W+'rPr/'+W+key) is not None for key in ('vanish','specVanish'))
        if depth==0 and plain(child) and s and safe and val(child.find(W+'rPr/'+W+'vertAlign'))!='subscript':
            group.append((pos,pos+len(s),child))
        else:
            if group:yield group
            group=[]
        pos+=len(s)
        for f in child.iter(W+'fldChar'):
            op=f.get(W+'fldCharType')
            if op=='begin':depth+=1
            if op=='end':depth-=1
            must(depth>=0,'引文段跨越域边界')
    must(depth==0,'引文段含未闭合域')
    if group:yield group

def write_fields(p,matches,targets,mapping):
    """Replace each selected token once; do not merge adjacent runs or mutate unselected text."""
    pending=list(matches)
    for group in list(editable_groups(p)):
        lo=group[0][0];hi=group[-1][1]
        hits=[m for m in pending if lo<=m.start() and m.end()<=hi]
        if not hits:continue
        for a,b,r in group:
            overlap=[m for m in hits if m.start()<b and m.end()>a]
            if not overlap:continue
            cursor=a;s=text(r)
            for m in overlap:
                if cursor<m.start():r.addprevious(literal(r,s[cursor-a:m.start()-a]))
                if a<=m.start()<b:
                    for n in numbers(m[1]):
                        for item in field(r,targets[n],mapping[n]):r.addprevious(item)
                cursor=max(cursor,m.end())
            if cursor<b:r.addprevious(literal(r,s[cursor-a:]))
            p.remove(r)
        pending=[m for m in pending if m not in hits]
    must(not pending,'选区跨越域、下标、超链接、书签、换行、制表符或复杂对象，保留原稿')

def convert_tree(parts,doc,approved,*,spans=None,order='keep',ids=None,exclude_spans=None):
    """Stage all changes before committing. ids allows original paragraph numbers after layout."""
    from ..styles import Styles
    from .field_utils import spanning_fields
    styles=Styles(parts)
    protected=spanning_fields(doc)
    selected=normalize_selection(approved,spans)
    exclusions=normalize_selection([],exclude_spans) if exclude_spans not in (None,{}) else {}
    checked_exclusions=set()
    must(order in ('keep','first'),'排序模式只支持 keep 或 first')
    must(not any(k.lower().startswith(('_xmlsignatures/','word/activex/')) or
                 k.lower().endswith('vbaproject.bin') for k in parts),'签名、宏及 ActiveX 稿另行核查')
    must(not plugin(doc),'保留文献插件域，交原插件处理')
    must(not any(next(doc.iter(W+x),None) is not None for x in
                 ('ins','del','moveFrom','moveTo','fldSimple','altChunk','pPrChange','rPrChange','sectPrChange')),
         '修订或简单域需专项核查')
    if 'word/settings.xml' in parts:
        settings=parse(parts['word/settings.xml'])
        must(all(settings.find(W+x) is None for x in ('documentProtection','trackRevisions')),'保护/修订模式下不自动转换')
    base=max([int(x.get(W+'id')) for x in doc.iter(W+'bookmarkStart')]+[0])+1
    refs={};targets={};slots=[];found={};used=[];unselected=[]
    for zone,index,original in sections(doc):
        i=index if ids is None else ids.get(original)
        if zone=='refs' or i in selected:
            must(original not in protected,'跨段域内不转换书目与引文，段 '+str(i))
        if zone=='refs':
            must(not styles.list_info(original) and not styles.incomplete(original),
                 '文献区继承列表或样式链不完整，不覆盖原编号，段 '+str(i))
            p=deepcopy(original)
            m=PREFIX.match(text(p))
            must(m and not label(p) and not list(p.iter(W+'fldChar')),'文献区已有域、自动编号或非单段条目，单独核查段 '+str(i))
            n=int(m[1])
            must(n>0 and n not in refs and (order=='first' or n==len(refs)+1),'文献编号有重号、缺号或乱序')
            rest=m.end()
            for r in list(p):
                if not rest:break
                if r.tag==W+'pPr':continue
                must(plain(r),'编号含复杂域或书签，不覆盖')
                s=text(r);cut=min(rest,len(s));rest-=cut
                if cut<len(s):p.replace(r,literal(r,s[cut:]))
                else:p.remove(r)
            must(text(p).strip(),'空书目')
            slots.append(original);refs[n]=p;targets[n]='Bib_'+sha(text(p).encode())[:24]
            continue
        t=text(original)
        tokens={(m.start(),m.end(),m[0]):m for m in TOKEN.finditer(t)}
        excluded=exclusions.get(i,set())
        if excluded:
            must(excluded<=tokens.keys(),'排除选区与原文不符，段 '+str(i))
            checked_exclusions.add(i)
        choices=selected.get(i)
        must(not (excluded & (choices or set())),'引文与排除选区冲突，段 '+str(i))
        hits=[]
        for token,m in tokens.items():
            if token in excluded:continue
            if zone=='body' and i in selected and (token in choices if choices is not None else not array_like(t,m.start())):
                hits.append(m)
            elif not clear_index(t,m):
                # A Latin surname or a year can precede a real reference. A skipped number
                # cannot be allowed to silently target another paper after a reorder.
                unselected.append((i,m.start(),m.end(),m[0]))
        if zone!='body' or i not in selected:continue
        if choices is not None:must(len(hits)==len(choices),'选区与原文不符，段 '+str(i))
        must(hits,'未发现可自动转换的引文，数组或英文紧邻编号请明确指定选区，段 '+str(i))
        found[i]=(original,deepcopy(original),hits)
        for m in hits:used.extend(numbers(m[1]))
    must(refs and len(set(targets.values()))==len(refs),'缺文献或文献重复')
    must(not set(targets.values()).intersection(x.get(W+'name') for x in doc.iter(W+'bookmarkStart')),'已有同名书签')
    must(set(found)==set(selected),'段号无效或不属于正文')
    must(checked_exclusions==set(exclusions),'排除选区的段号无效')
    must(set(used)==set(refs),'引文与文末编号不完整，缺文献 '+str(sorted(set(used)-set(refs)))+
         '，未引用 '+str(sorted(set(refs)-set(used))))
    ordered=list(dict.fromkeys(used)) if order=='first' else list(refs)
    mapping={old:n for n,old in enumerate(ordered,1)}
    if order=='first' and (ordered!=list(refs) or any(k!=v for k,v in mapping.items())):
        must(not unselected,'未确认的引文可能仍使用旧编号，按段号、起点、终点、原文列示 '+str(unselected[:12])+
             '。用 spans 确认引用或 exclude_spans 排除非引文。')
        must(not any(TOKEN.search(text(p)) for p in doc.iter(W+'p') if p.getparent().tag!=W+'body'),
             '表格或文本框含疑似引文，暂不重排')
        for name in ('word/footnotes.xml','word/endnotes.xml'):
            if name in parts:must(not TOKEN.search(text(parse(parts[name]))),'注释含疑似引文，暂不重排')
        must(all(p.getnext() is q for p,q in zip(slots,slots[1:])),'文献条目未连续，保留原顺序')
        must(all(not list(p.iter(W+'sectPr')) and all(x.tag in (W+'pPr',W+'hyperlink') or plain(x)
                 for x in p) for p in slots),'文献条目含分节、书签或复杂对象，不移动')
    temp=dict(parts)
    nid=add_numbering(temp,doc)
    for n,p in refs.items():mark(p,nid,base+mapping[n],targets[n])
    for original,p,hits in found.values():write_fields(p,hits,targets,mapping)
    for original,p,_ in found.values():original[:]=list(p)
    for original,n in zip(slots,ordered):original[:]=list(refs[n])
    parts.update(temp)
    return targets,mapping
