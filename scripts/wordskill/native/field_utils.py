"""OOXML helpers. No edits by paragraph.text; retain non-number runs verbatim."""
import re, copy
from collections import Counter
from lxml import etree as E
from . import xmlops as F
from ..conventions import CHAPTER, CHAPTER_PREFIX, QUANTITY

W, M, make, find, value, txt = F.W, F.M, F.make, F.find, F.value, F.txt
SPACE = '{http://www.w3.org/XML/1998/namespace}space'
# Chinese list prefixes count only on an already confirmed h1, never on an inferred list item.
CN_SECTION = re.compile(r'^\s*((?:[一二三四五六七八九]?十[一二三四五六七八九]?|[一二三四五六七八九]))、\s*(?=\S)')
LEVEL = re.compile(r'^\s*((?:\d+[.．]){1,8}\d+)(?![.．]\d)(?=\s|[\u3400-\u9fff])\s*')

def raw(p):
    return ''.join(t.text or '' for t in p.iter(W+'t'))

def new(tag, **attr):
    return E.Element(W+tag, {W+k:str(v) for k,v in attr.items()})

def issue(emit,code,i,p,actual,want,status='待复核',detail='',anchor=''):
    emit(code, '原段 '+str(i), str(actual), str(want), status, detail,
         pid=i, anchor=(anchor or txt(p))[:42])

def chinese_num(s):
    if s.isdecimal():
        return int(s)
    result, carry = 0, 0
    for a in s.replace('两','二').replace('〇','零'):
        if a in ('十','百'):
            result += (carry or 1) * (10 if a=='十' else 100)
            carry = 0
        else:
            carry = '零一二三四五六七八九'.index(a)
    return result+carry

def chunks(p):
    """Enumerate only consecutive, plain direct runs outside all fields."""
    active = []
    depth = 0
    for r in p:
        if (depth == 0 and r.tag == W+'r'
            and all(t.tag in (W+'t', W+'rPr') for t in r)
            and len(r.findall(W+'t')) == 1 and raw(r)):
            active.append(r)
            continue
        if active:
            yield active
            active = []
        for marker in r.iter(W+'fldChar'):
            kind=marker.get(W+'fldCharType')
            if kind=='begin':depth+=1
            elif kind=='end':depth=max(0,depth-1)
    if active:
        yield active

def simple_prefix(p, n):
    children=[r for r in p if r.tag not in (W+'pPr',W+'bookmarkStart',W+'proofErr')]
    chunk=next(chunks(p), [])
    return chunk if chunk and children[0] is chunk[0] and sum(len(raw(r)) for r in chunk)>=n else []

def literal(s, exemplar=None):
    r=new('r')
    if exemplar is not None and find(exemplar,'rPr') is not None:
        r.append(copy.deepcopy(find(exemplar,'rPr')))
    if s=='\t':
        r.append(new('tab'))
    else:
        t=new('t'); t.text=s
        t.set(SPACE,'preserve'); r.append(t)
    return r

def replace(chunk, spans):
    """Replace sorted non-overlapping spans, retaining each untouched run's format."""
    if not spans:
        return
    p=chunk[0].getparent()
    start=p.index(chunk[0])
    ranges=[]
    offset=0
    for r in chunk:
        s=raw(r); ranges.append((offset,offset+len(s),r)); offset+=len(s)
    def copy_region(lo,hi):
        for a,b,r in ranges:
            if b<=lo or a>=hi:continue
            yield r if a>=lo and b<=hi else literal(raw(r)[max(0,lo-a):hi-a],r)
    result=[]
    prev=0
    for a,b,new_runs in spans:
        if not prev<=a<=b<=offset:raise ValueError('编号替换范围冲突')
        result.extend(copy_region(prev,a)); result.extend(new_runs)
        prev=b
    result.extend(copy_region(prev,offset))
    for r in chunk:p.remove(r)
    for j,child in enumerate(result):
        p.insert(start+j,child)

def instr(p):
    return ' '.join(x.text or '' for x in p.iter(W+'instrText'))

def field(name, cached, exemplar=None):
    holder=new('p')
    F.field(holder,name,str(cached))
    if exemplar is not None and find(exemplar,'rPr') is not None:
        for r in holder:r.insert(0,copy.deepcopy(find(exemplar,'rPr')))
    return list(holder)

def _pieces(chunk,a,b):
    offset=0
    for r in chunk:
        end=offset+len(raw(r))
        if a<end and offset<b:
            yield max(a,offset)-a,min(b,end)-a,r
        offset=end
        if end>=b:break


def _same_style(pieces):
    def style(r):
        prop=find(r,'rPr')
        return E.tostring(prop,with_tail=False) if prop is not None and len(prop) else b''
    return len({style(r) for _,_,r in pieces})<=1


def exemplars(chunk,m):
    """Keep each component's formatting. Refuse internally mixed SEQ digits."""
    if not chunk or not m:return None
    if 'chapter' in m.groupdict() and m['chapter']:
        spans=(m.span('chapter'),(m.end('chapter'),m.start('seq')),m.span('seq'))
    else:
        spans=(m.span(2),)*3
    picks=[]
    for a,b in spans:
        pieces=list(_pieces(chunk,a,b))
        if not pieces or not _same_style(pieces):return None
        picks.append(pieces[0][2])
    return picks


def _reference(chunk,a,b,bookmark,value):
    pieces=list(_pieces(chunk,a,b))
    first=pieces[0][2]
    code='REF '+bookmark+r' \h'
    if _same_style(pieces):
        return field(code,value,first)
    if len(value)!=b-a:return None
    # A single result can contain several runs. Preserve their boundaries
    # when the length is stable and ask Word to retain direct formatting.
    nodes=field(code+r' \* MERGEFORMAT',value,first)
    idx=next(i for i,r in enumerate(nodes) if r.find(W+'t') is not None)
    nodes[idx:idx+1]=[literal(value[lo:hi],r) for lo,hi,r in pieces]
    return nodes


def list_info(p,styles):
    from ..styles import resolve_numbering
    def chain():
        pr=find(p,'pPr')
        yield pr
        s=value(pr,'pStyle') or next((k for k,st in styles.items()
            if st.get(W+'type')=='paragraph' and st.get(W+'default') in ('1','true','on')),None)
        seen=set()
        while s in styles and s not in seen:
            seen.add(s)
            st=styles[s]
            yield find(st,'pPr')
            s=value(st,'basedOn')
    return resolve_numbering(chain())

def settings(parts):
    if 'word/styles.xml' not in parts:return {}
    return {s.get(W+'styleId'):s for s in F.parse(parts['word/styles.xml']).findall(W+'style')}

class Sequence:
    """Use a separate SEQ counter for each combination of kind and chapter."""
    def __init__(self,parts,root,separator="-",*,fixed_chapters=None):
        self.separator=separator
        self.confirmed=fixed_chapters or {}
        self.fixed=False
        self.styles=settings(parts)
        self.bm_id=1+max([int(b.get(W+'id')) for b in root.iter(W+'bookmarkStart')
                          if b.get(W+'id','').isdecimal()]+[0])
        self.names={b.get(W+'name','').lower() for b in root.iter(W+'bookmarkStart')}
        self.previous=frozenset(self.names)
        self.chapter=0
        self.active=self.dynamic=False
        self.counts=Counter()
        self.chapters_seen=set()

    def boundary(self,p,role,index=None):
        if role=='back':
            self.active=False
        if role!='h1':return
        text=raw(p)
        m=CHAPTER.match(text) or CHAPTER_PREFIX.match(text)
        if m and (not text[m.end():].strip() or
                  (m.re is CHAPTER and m[2] and
                   (len(m[2])>3 or QUANTITY.match(text[m.end():])))):
            m=None
        s=value(find(p,'pPr'),'pStyle')
        native=bool(list_info(p,self.styles))
        if not native and not m:
            m = CN_SECTION.match(text)
        # Native chapter lists with dynamic STYLEREF use real Heading 1.
        self.dynamic=bool(native and not m and F.key(value(self.styles.get(s),'name')) in ('heading1','标题1'))
        self.chapter=(int(m[2]) if m and m.re is CHAPTER_PREFIX else
                      chinese_num(m[1] or m[2]) if m else self.chapter+1)
        self.active=bool(self.chapter>0 and (m or self.dynamic) and self.chapter not in self.chapters_seen)
        self.fixed=str(index) in self.confirmed
        if self.fixed and not (self.active and self.dynamic and self.confirmed[str(index)]==self.chapter):
            raise ValueError('fixed_chapters 与自动编号的一级标题或当前章号不符，请复核原段 '+str(index))
        self.chapters_seen.add(self.chapter)
        self.counts.clear()

    def review_prefix(self,p,index,emit,module):
        # An explicit literal survives a refresh even if the heading moves.
        # Recheck the saved markup, not positional approvals from an old plan.
        if self.dynamic and self.active:
            code=instr(p)
            if (re.search(r'\bSEQ\s+Th(?:Table|Fig|Eq)C[0-9]+\b',code,re.I)
                    and not re.search(r'\bSTYLEREF\b',code,re.I)):
                issue(emit,module+'.fixed_chapter',index,p,self.chapter,'check chapter prefix',
                      '待复核','章号前缀为固定数字。移动或增删章节后请核对前缀、章内序号和正文引用。')

    def number(self,kind,i,example=None,*,segments=None):
        prefix,dash,counter=segments or (example,example,example)
        alias='Th'+kind
        name=alias+str(i)
        while name.lower() in self.names:name+='x'
        self.names.add(name.lower())
        ident=self.bm_id; self.bm_id+=1
        elems=[new('bookmarkStart',id=ident,name=name)]
        # Writer 24.2 imports STYLEREF \s as heading text and ignores SEQ \s 1
        # for restarts. Numeric STYLEREF and chapter-local counters work in both.
        if self.dynamic and not self.fixed:
            elems+=field(r'STYLEREF 1 \n \t \* ARABIC',self.chapter,prefix)
        else:
            elems.append(literal(str(self.chapter),prefix))
        command='SEQ '+alias+'C'+str(self.chapter)+r' \* ARABIC'
        elems.append(literal(self.separator,dash))
        elems+=field(command,self.counts[kind],counter)
        elems.append(new('bookmarkEnd',id=ident))
        return name,elems

def spanning_fields(root):
    """Top-level paragraphs touching a complex field across paragraph boundaries."""
    depth=0
    protected=set()
    for node in root.find(W+"body"):
        inside=depth>0
        for marker in node.iter(W+"fldChar"):
            kind=marker.get(W+"fldCharType")
            if kind=="begin":depth+=1
            elif kind=="end":
                if not depth:inside=True
                depth=max(depth-1,0)
        if inside or depth:protected.add(node)
    return protected


def bind_refs(rows,options,emit,pattern,kind_for_match,targets,old_numbers,code,context_check=None,*,previous=()):
    """Only label the numeric span, so punctuation and the source wording survive."""
    from ..number_labels import unbound_groups
    explicit=options.get('targets',{})
    if not isinstance(explicit,dict):raise ValueError('targets 应为按段落和提及定位的对象')
    used=set()
    kinds=('Table','Fig') if code=='captions' else ('Eq',)
    protected=spanning_fields(rows[0][1].getroottree().getroot()) if rows else set()
    for i,p,role,_ in rows:
        if role not in ('body','inline','source','zh','en'):continue
        if p in protected:
            if pattern.search(raw(p)):
                issue(emit,code+'.field',i,p,'跨段域','保留并复核','待复核','不改写跨段域中的提及')
            continue
        original=list(chunks(p))
        # Preserve context, including text outside a run boundary such as a
        # bookmark, even after replacing an earlier mention with a REF field.
        offsets={};cursor=0
        for r in p:
            offsets[r]=cursor
            cursor+=len(raw(r))
        full=raw(p)
        groups=list(unbound_groups(p,full,kinds))
        grouped={span for group in groups for span in group}
        if groups:
            issue(emit,code+'.ambiguous',i,p,len(groups),'matching REF targets',
                  '待复核','并列或范围编号无法逐个确认，已保留原文')
        # A bookmark, hyperlink or other protected element may start a new
        # editable run in the middle of an ordinary word. Validate the number
        # against the entire paragraph before replacing a local match.
        complete={m.span('number') for m in pattern.finditer(full)}
        for chunk in original:
            text=''.join(map(raw,chunk)); spans=[]
            for m in pattern.finditer(text):
                kind=kind_for_match(m)
                a,b=m.span('number'); mark=m.group()
                selected=str(i)+':'+mark
                base=offsets[chunk[0]]
                if (base+a,base+b) in grouped:
                    if selected in explicit:used.add(selected)
                    continue
                if context_check:
                    begin=offsets[chunk[0]]+m.start();end=begin+len(mark)
                    why=context_check(full[:begin],full[end:],mark,selected in explicit)
                    if why:
                        if selected in explicit:used.add(selected)
                        issue(emit,code+'.ambiguous',i,p,full[max(0,begin-9):end+9],
                              '明确的图表引用','待复核',why+'，已保留原文')
                        continue
                if (base+a,base+b) not in complete:
                    continue
                old=(kind,int(m['chapter']) if m['chapter'] else None,int(m['seq']))
                candidates=old_numbers.get(old,[])
                pid=explicit.get(selected)
                if selected in explicit:
                    used.add(selected)
                    if type(pid)!=int or pid not in targets or targets[pid][0]!=kind:
                        raise ValueError('正文引用指定的目标不存在或类别不符 '+selected)
                else:
                    pid=candidates[0] if len(candidates)==1 else None
                if pid not in targets:
                    issue(emit,code+'.ref',i,p,mark,'一个可用的目标','待复核',
                          '重复或找不到原始编号，需明确目标段号' if len(candidates)!=1 else '目标含已有域或结构，须单独核对')
                    continue
                _,new_no,bookmark=targets[pid]
                if new_no is None:
                    issue(emit,code+'.ref',i,p,mark,'先确认章节','待复核',
                          '已匹配手打题注，章节未确认，保留原文',anchor=mark)
                    continue
                if options.get('apply') is True and bookmark:
                    if bookmark.lower() in previous and selected not in explicit:
                        issue(emit,code+'.ref',i,p,mark,'confirm target','待复核',
                              '目标已有编号域，旧号可能已重排。核对后用 targets 明确指定。')
                        continue
                    replacements=_reference(chunk,a,b,bookmark,new_no)
                    if not replacements:
                        issue(emit,code+'.ambiguous',i,p,mark,'preserve emphasis','待复核',
                              '编号内格式不同且长度变化，保留原文。')
                        continue
                    spans.append((a,b,replacements))
                    issue(emit,code+'.ref',i,p,mark,new_no,'已修复','转为原生引用，目标原段 '+str(pid),new_no)
                else:
                    issue(emit,code+'.ref',i,p,mark,'原生引用 '+new_no,'待复核',
                          '目标序列受保护，未联动' if options.get('apply') is True else '手动提及，未联动')
            replace(chunk,spans)
    missing=set(explicit)-used
    if missing:raise ValueError('未找到明确指定的正文提及 '+str(sorted(missing)))

def inspect_links(root,rows,emit,code,prefixes):
    """Detect stale generated REF caches and missing destinations, never overwrite existing fields."""
    found={}
    for p in root.iter(W+'p'):
        active={}
        for c in p:
            if c.tag==W+'bookmarkStart' and c.get(W+'name','').startswith(prefixes):
                active[c.get(W+'id')]=[c.get(W+'name'),'']
            elif c.tag==W+'bookmarkEnd' and c.get(W+'id') in active:
                name,content=active.pop(c.get(W+'id'))
                found.setdefault(name,[]).append(content)
            elif active:
                for v in active.values():v[1]+=raw(c)
    for i,p,role,_ in rows:
        if role=='toc':continue
        fields=[]
        for r in p.findall(W+'r'):
            token=find(r,'fldChar')
            ty=token.get(W+'fldCharType') if token is not None else ''
            if ty=='begin':fields.append(['','',False])
            elif fields and ty=='separate':fields[-1][2]=True
            elif fields and ty=='end':
                cmd,cache,_=fields.pop()
                m=re.match(r'^\s*REF\s+"?(\w+)',cmd,re.I)
                if m and m[1].startswith(prefixes):
                    ok=found.get(m[1])==[cache] and bool(cache)
                    issue(emit,code+'.link',i,p,cache or '空结果',str(found.get(m[1],'缺书签')),
                          '通过' if ok else '待复核','书签 '+m[1]+' 与显示值比对')
            elif fields:
                if fields[-1][2]:fields[-1][1]+=raw(r)
                else:fields[-1][0]+=instr(r)
