"""Address sections by number, preserve unrelated settings and isolate header/footer edits."""
import copy, posixpath, re
from lxml import etree as ET
from . import xmlops as f
from .field_utils import list_info, settings
W,R=f.W,f.R

def enabled(x):
    return x is not None and x.get(W+'val','1').lower() not in ('0','false','off')
def _label(x):
    return ''.join(t.text or '' for t in x.iter(W+'instrText'))
def _plain(x):
    return not any(next(x.iter(W+k),None) is not None for k in ('tbl','drawing','object','pict','altChunk','ins','del','sdt','hyperlink','fldSimple','bookmarkStart')) and len(x.findall(W+'p'))==1 and all(re.match(r'^\s*(PAGE|STYLEREF)\b',t.text or '',re.I) for t in x.iter(W+'instrText'))
def _split(body,rows,targets,emit):
    # Only split immediately before an existing top-level object. No renumbering of the caller's paragraph IDs.
    ps={i:p for i,p,r,s in rows if r not in ('skip','toc')}
    for i in sorted(set(targets)):
        if type(i)!=int or i not in ps:raise ValueError('分节锚点不属于可处理的顶层段落')
        p=ps[i];prev=p.getprevious()
        if prev is None or (prev.tag==W+'p' and f.find(f.find(prev,'pPr'),'sectPr') is not None):
            emit('SEC-SPLIT',f'段 {i}','已在节首','不重复分节','通过',pid=i)
            continue
        seg=next((s for s,items in f.section_map(body) if p in items),None)
        if seg is None or f.value(seg,'type') in ('continuous','evenPage','oddPage') or enabled(f.find(seg,'titlePg')):
            raise ValueError('无法直接拆分特殊分节或缺少分节信息')
        if prev.tag not in (W+'p',W+'tbl'):raise ValueError('分界前含保护结构')
        br=ET.Element(W+'p');pr=f.make(br,'pPr')
        f.make(pr,'spacing',before=0,after=0,line=20,lineRule='exact')
        f.make(f.make(pr,'rPr'),'sz',val=2);f.make(pr,'snapToGrid',val=0)
        pr.append(copy.deepcopy(seg));p.addprevious(br)
        f.make(seg,'type',val='nextPage')
        num=f.find(seg,'pgNumType')
        if num is not None:num.attrib.pop(W+'start',None)
        f.make(f.make(p,'pPr'),'pageBreakBefore',val=0)
        emit('SEC-SPLIT',f'段 {i}','与前文共节','另节起页','已修复',pid=i)

def notes(parts,opt,emit):
    from ..styles import Styles
    resolver=Styles(parts)
    style=opt.get('notes',{})
    keys={'font_pt':('size_pt',),'east_asia':('font_east_asia',),'latin':('font_latin','font_high_ansi')}
    rule={prop:value for key,value in style.items() for prop in keys[key]}
    for kind in ('footnote','endnote'):
        name='word/'+kind+'s.xml'
        if name not in parts:continue
        root=f.parse(parts[name])
        mismatches=held=total=measured=0
        for note in root.findall(W+kind):
            if note.get(W+'type','normal')!='normal':continue
            total+=1
            if not style:continue
            for p in note.iter(W+'p'):
                if any(x.tag not in (W+'pPr',W+'r') for x in p) or list(p.iter(W+'fldChar')):
                    held+=1
                    continue
                if not f.txt(p):continue
                results=resolver.check(p,rule,apply=opt.get('apply') is True)
                for row in results:
                    if row['status']=='已修复' or row.get('repairable'):
                        mismatches+=1
                    elif row['status']!='通过':
                        held+=1
                        continue
                    measured+=1
        changed=bool(mismatches and opt.get('apply'))
        if changed:parts[name]=f.xml(root)
        emit('SEC.notes',name,f'{total} 条，{mismatches} 个属性有差异',str(style) if style else '保留注释',
             '已修复' if changed else '待复核' if mismatches else '通过' if measured else '未适用')
        if held:emit('SEC.notes',name,f'{held} 处混合格式或保护内容','手工复核','待复核')

def link(sec,kind,side):
    return next((x for x in sec.findall(W+kind+'Reference') if x.get(W+'type')==side),None)

def attach(sec,kind,side,rid):
    item=link(sec,kind,side)
    if item is None:
        item=ET.Element(W+kind+'Reference')
        pos=next((i for i,x in enumerate(sec) if x.tag!=W+'headerReference' and
                   (kind=='header' or x.tag!=W+'footerReference')),len(sec))
        sec.insert(pos,item)
    item.set(W+'type',side)
    item.set(R+'id',rid)

def create_part(parts,links,types,kind,content):
    count=1
    taken={x.get('Id') for x in links}
    while f'word/{kind}{count}.xml' in parts or 'rSkill'+str(count) in taken:count+=1
    path=f'word/{kind}{count}.xml'
    rid='rSkill'+str(count)
    parts[path]=f.xml(content)
    ET.SubElement(links,f.REL+'Relationship',Id=rid,Type=R[1:-1]+'/'+kind,Target=path[5:])
    ET.SubElement(types,f.CT+'Override',PartName='/'+path,ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.'+kind+'+xml')
    return rid

def story(kind,text,auto=False):
    doc=ET.Element(W+('hdr' if kind=='header' else 'ftr'),nsmap={'w':W[1:-1]})
    p=ET.SubElement(doc,W+'p')
    f.make(f.make(p,'pPr'),'jc',val='center')
    if kind=='footer' and text:
        f.field(p,'PAGE','1')
    elif auto:
        f.field(p,r'STYLEREF 1 \n','')
        if not text.startswith((': ','. ')):
            ET.SubElement(ET.SubElement(p,W+'r'),W+'t',{'{http://www.w3.org/XML/1998/namespace}space':'preserve'}).text=' '
        f.field(p,'STYLEREF 1',text)
    elif text:
        ET.SubElement(ET.SubElement(p,W+'r'),W+'t').text=text
    return doc

def geometry(sec,spec,do,loc,emit):
    changes={}
    size=f.find(sec,'pgSz')
    if any(k in spec for k in ('size_cm','orientation')):
        current=size.get(W+'orient','portrait') if size is not None else 'portrait'
        orientation=spec.get('orientation',current)
        if 'size_cm' in spec:
            width,height=[round(v*1440/2.54) for v in spec['size_cm']]
            if 'orientation' not in spec:orientation='landscape' if width>height else 'portrait'
        elif size is not None:
            width,height=[int(size.get(W+k,'0')) for k in ('w','h')]
        else:
            width=height=0
        if not min(width,height)>0:raise ValueError('缺少原纸张宽高，需提供 size_cm')
        if (width>height)!=(orientation=='landscape'):width,height=height,width
        changes['pgSz']=dict(w=width,h=height,orient=orientation)
    if 'margins_cm' in spec:
        mar=f.find(sec,'pgMar')
        required={'left','right','top','bottom','gutter','header','footer'}
        if mar is None and set(spec['margins_cm'])!=required:raise ValueError('首次设置边距须提供全部七项')
        changes['pgMar']={k:round(v*1440/2.54) for k,v in spec['margins_cm'].items()}
    if 'page_format' in spec or 'start' in spec:
        changes['pgNumType']={}
        if 'page_format' in spec:changes['pgNumType']['fmt']=spec['page_format']
        if 'start' in spec:changes['pgNumType']['start']=spec['start']
    if 'pgMar' in changes or 'pgSz' in changes:
        def dim(tag,key):
            el=f.find(sec,tag)
            return int(changes.get(tag,{}).get(key,el.get(W+key,0) if el is not None else 0))
        width,height=(dim('pgSz',k) for k in ('w','h'))
        if width and width<=sum(dim('pgMar',k) for k in ('left','right','gutter')):
            raise ValueError('边距超过页面可用宽度')
        if height and height<=sum(abs(dim('pgMar',k)) for k in ('top','bottom')):
            raise ValueError('边距超过页面可用高度')
    for tag,attrs in changes.items():
        obj=f.find(sec,tag)
        current={k:obj.get(W+k) if obj is not None else None for k in attrs}
        diff={k:v for k,v in attrs.items() if current[k]!= (str(v) if v is not None else None)}
        if diff and do:f.make(sec,tag,**diff)
        emit('SEC.'+tag,loc,str(current),str(attrs),'已修复' if diff and do else '待复核' if diff else '通过','尺寸单位为 twip')

def run(parts,root,rows,options,emit):
    body=f.find(root,'body')
    do=options.get('apply') is True
    plan=options.get('sections',{})
    targets=options.get('break_before',[])
    if targets and do:_split(body,rows,targets,emit)
    if targets and not do:
        emit('SEC.plan','文档','待分节段号 '+str(targets),'按分节后节号检查','待复核')
        plan={}
    segments=list(f.section_map(body))
    if any(int(k)>len(segments) for k in plan):raise ValueError('指定节号超出文档范围')
    settings_node=f.parse(parts['word/settings.xml']) if 'word/settings.xml' in parts else None
    parity=enabled(f.find(settings_node,'evenAndOddHeaders'))
    relpath='word/_rels/document.xml.rels'
    links=f.parse(parts[relpath]) if relpath in parts else ET.Element(f.REL+'Relationships',nsmap={None:f.REL[1:-1]})
    types=f.parse(parts['[Content_Types].xml']) if '[Content_Types].xml' in parts else None
    prev={};changed=False
    styles=settings(parts)
    roles={p:r for _,p,r,_ in rows}
    for j,(sec,ps) in enumerate(segments,1):
        spec=plan.get(str(j),{})
        loc=f'第 {j} 节'
        for kind in ('header','footer'):
            for side in ('default','even','first'):
                ref=link(sec,kind,side)
                if ref is not None:prev[kind,side]=ref.get(R+'id')
        if not spec:
            emit('SEC.scope',loc,f'{len(ps)} 个顶层段落','保留分节设置','未适用')
            continue
        geometry(sec,spec,do,loc,emit)
        for option in ('header','even_header','first_header','footer_page','even_footer_page','first_footer_page'):
            if option not in spec:continue
            kind='header' if option.endswith('header') else 'footer'
            side=option.split('_')[0] if option.startswith(('even_','first_')) else 'default'
            name=loc+' '+option
            if (side=='even' and not parity) or (side=='first' and not enabled(f.find(sec,'titlePg'))):
                emit('SEC.story',name,'未启用对应版式','核实奇偶页或首页不同设置','待复核')
                continue
            rid=prev.get((kind,side))
            rel=next((x for x in links if x.get('Id')==rid and x.get('Type','').endswith('/'+kind)
                      and x.get('TargetMode','Internal')=='Internal'),None)
            path=posixpath.normpath(posixpath.join('word',rel.get('Target',''))).lstrip('/') if rel is not None else None
            old=f.parse(parts[path]) if path in parts else None
            if rid and (old is None or not _plain(old)):
                emit('SEC.story',name,'复杂或断开的页眉页脚','保留原部件并复核','待复核')
                continue
            target=spec[option]
            auto=False
            if target=='{chapter}':
                heads=[p for p in ps if roles.get(p)=='h1']
                if len(heads)!=1 or not f.txt(heads[0]):
                    emit('SEC.story',name,'章标题不唯一','核实分节或指定文字','待复核')
                    continue
                h=heads[0]
                target=f.txt(h)
                if list_info(h,styles):
                    sid=f.value(f.find(h,'pPr'),'pStyle')
                    if f.key(f.value(styles.get(sid),'name')) not in ('heading1','标题1'):
                        emit('SEC.story',name,'自定义编号样式','明确章标题文本','待复核')
                        continue
                    auto=True
            actual=f.txt(old) if old is not None else ''
            code=_label(old) if old is not None else ''
            if kind=='footer':
                ok=bool(re.search(r'\bPAGE\b',code,re.I)) and not re.sub(r'[\s0-9IVXLCDMivxlcdmⅠ-Ⅻ]+','',actual)
                expected='PAGE'
            elif auto:
                ok=len(re.findall(r'\bSTYLEREF\s+1\b',code,re.I))==2
                expected='STYLEREF 1'
            else:
                ok=actual==target and not code.strip()
                expected=target
            if do and not ok:
                if types is None:raise ValueError('缺少部件类型清单')
                new_id=create_part(parts,links,types,kind,story(kind,target,auto))
                attach(sec,kind,side,new_id)
                # Pin the next section to the previous effective story. A new
                # reference here must not change later unselected sections.
                if j<len(segments) and link(segments[j][0],kind,side) is None:
                    previous=rid or create_part(parts,links,types,kind,story(kind,''))
                    attach(segments[j][0],kind,side,previous)
                changed=True
            emit('SEC.story',name,actual or '空',expected,'通过' if ok else '已修复' if do else '待复核','显示效果需刷新域后核对')
    if changed:
        parts[relpath]=f.xml(links)
        parts['[Content_Types].xml']=f.xml(types)
    notes(parts,options,emit)
