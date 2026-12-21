"""Table audit and scoped OOXML layout edits. No I/O or page-count guesses."""
import copy
import math
import re
from lxml import etree as ET
from ..conventions import TABLE_LABEL, CONTINUED, continuation

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
M = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'
NUM = re.compile(r'(?:[（(]?[￥¥$]?[+＋\-−－]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?[%％]?[）)]?)')
GAP = {'', '—', '——', '–', '-', '…', 'N/A'}
CAP = re.compile(r'^(续?表|'+TABLE_LABEL+r'(?=\s))\s*([A-Z]?\d+(?:[.\-－]\d+)*)',re.I)
ORDERS = {
    'tblPr': 'tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription tblPrChange',
    'trPr': 'cnfStyle divId gridBefore gridAfter wBefore wAfter cantSplit trHeight tblHeader tblCellSpacing jc hidden',
    'tcPr': 'cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark',
    'pPr': 'pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange',
    'rPr': 'rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs em lang',
    'tr': 'tblPrEx trPr tc', 'tc': 'tcPr p', 'p': 'pPr r', 'r': 'rPr t',
    'tbl': 'tblPr tblGrid tr',
}
PROTECTED = set(W+x for x in (
    'sdt sdtContent fldSimple fldChar instrText bookmarkStart bookmarkEnd commentRangeStart '
    'commentRangeEnd commentReference footnoteReference endnoteReference ins del moveFrom moveTo '
    'pPrChange rPrChange tblPrChange trPrChange tcPrChange object drawing pict hyperlink smartTag '
    'permStart permEnd sectPr tblpPr gridBefore gridAfter tblPrEx hMerge vMerge numPr br cr '
    'textDirection bidiVisual tl2br tr2bl hidden customXml sym altChunk'
).split())


def _text(el):
    return ''.join(x.text or '' for x in el.iter(W+'t')).strip()


def _prop(node, name, **attrib):
    target = node.find(W+name)
    if target is None:
        target = ET.Element(W+name)
        seq = ORDERS.get(ET.QName(node).localname, '').split()
        before = {W+x for x in seq[seq.index(name)+1:]} if name in seq else set()
        node.insert(next((i for i,x in enumerate(node) if x.tag in before),len(node)),target)
    for key, val in attrib.items():
        if val is None:target.attrib.pop(W+key,None)
        else:target.set(W+key,str(val))
    return target


def _remove(node,*names):
    for name in names:
        for x in node.findall(W+name):node.remove(x)


def _val(node, path, attr='val', default=''):
    target=node.find('/'.join(W+x for x in path.split('/')))
    return default if target is None else target.get(W+attr,default)


def _flag(node, path):
    return _val(node,path,default='1') not in ('false','off','0') and node.find('/'.join(W+x for x in path.split('/'))) is not None


def _section_width(table):
    """The following sectPr holds this table's containing section, even on a rotated page."""
    for n in table.itersiblings():
        sec=n if n.tag==W+'sectPr' else n.find(W+'pPr/'+W+'sectPr') if n.tag==W+'p' else None
        if sec is not None:
            if int(_val(sec,'cols','num','1')) != 1 or len(sec.findall(W+'cols/'+W+'col'))>1:
                raise ValueError('分栏版面需按栏宽单独核对')
            mar=sec.find(W+'pgMar')
            if mar is None or W+'left' not in mar.attrib or W+'right' not in mar.attrib:break
            width=int(_val(sec,'pgSz','w','0'))-sum(int(mar.get(W+k,'0')) for k in ['left','right','gutter'])
            if width>0:return width
            break
    raise ValueError('无法确定节内可用宽度')


def _simple(t, ncol):
    if len(list(t.iter(W+'tbl')))>1:return '嵌套表'
    if any(x.tag in PROTECTED or x.tag in (M+'oMath',M+'oMathPara') for x in t.iter()):return '域、批注、书签、合并、修订或其他受保护对象'
    if any(_val(cell,'tcPr/gridSpan',default='1')!='1' for cell in t.iter(W+'tc')):return '合并单元格'
    if not ncol or any(len(r.findall(W+'tc'))!=ncol for r in t.findall(W+'tr')):return '不规则表格网格'
    if any(x.tag not in (W+'tblPr',W+'tblGrid',W+'tr') for x in t):return '非标准表级对象'
    if any(_flag(p,'pPr/pageBreakBefore') for p in t.iter(W+'p')):return '单元格含手工分页'
    if any(next(x.iter(W+'tab'),None) is not None for x in t.iter(W+'r')):return '单元格已有显式制表符'
    return ''


def _size(v):
    if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or v<=0:
        raise ValueError('尺寸和相对列宽须为正数')
    return v


def _widths(t,opt,area):
    old=[int(x.get(W+'w','0')) for x in t.findall(W+'tblGrid/'+W+'gridCol')]
    target=round(_size(opt['width_cm'])*1440/2.54) if 'width_cm' in opt else min(area, sum(old) or area)
    if target>area+2:raise ValueError('指定表宽超过本节可用宽度')
    target=min(area,target)
    ratio=opt.get('widths',old if all(old) else [1]*len(old))
    if not isinstance(ratio,list) or len(ratio)!=len(old):raise ValueError('列宽比例数量与实际列数不符')
    total=sum(_size(w) for w in ratio)
    widths=[round(target*w/total) for w in ratio]
    widths[-1]+=target-sum(widths)
    if min(widths)<420:raise ValueError('至少一列过窄，改用指定列宽或横向页面')
    return widths


def _columns(cells, width, opt, heads):
    def as_set(k):
        x=opt.get(k,[])
        if not isinstance(x,list) or any(type(c)!=int or c<1 or c>len(width) for c in x) or len(set(x))!=len(x):
            raise ValueError('列号须为不重复的有效整数，从 1 开始')
        return {c-1 for c in x}
    decimal,right=as_set('decimal'),as_set('right')
    if decimal & right:raise ValueError('同一列不能同时指定右对齐及小数点对齐')
    auto='decimal' not in opt and 'right' not in opt
    points={}; manual=[]
    for c,w in enumerate(width):
        vals=[_text(r[c]) for r in cells[heads:]]
        data=[v for v in vals if v not in GAP]
        simple=all(len(r[c].findall(W+'p'))==1 for r in cells[heads:])
        if not (simple and data and all(NUM.fullmatch(v) for v in data)):
            if c in decimal or c in right:raise ValueError('指定数值列含多段或非数字，请核对第%d列'%(c+1))
            continue
        if auto:
            if any(re.search(r'(编号|编码|学号|序号|年份|日期|代码|电话)',_text(r[c])) for r in cells[:heads]):continue
            if any(re.fullmatch(r'0\d+',v) for v in data):continue
            (decimal if any('.' in v for v in data) else right).add(c)
        if c in decimal:
            # Explicit decimal tab, relative to start of text area. Keep all digits and punctuation.
            after=max([len(v.split('.',1)[1]) if '.' in v else 0 for v in data])
            before=max(len(v.split('.',1)[0]) for v in data)
            size=max([int(z.get(W+'val','21'))*10 for row in cells[heads:] for z in row[c].iter(W+'sz')]+[210])
            if opt.get('font_pt') is not None:size=round(_size(opt['font_pt'])*2)*10
            reserve=round(size*(.6+after*.54))
            stop=w-160-reserve
            if stop<round(.5*size*before):
                right.add(c);manual.append(c+1)
            else:points[c]=stop
    return points,right,manual


def _border(width):
    eights=round(_size(width)*8)
    if not 2<=eights<=96:raise ValueError('边框宽度须在 0.25 至 12 磅之间')
    return eights


def _edges(pr,name,top,bottom):
    _remove(pr,name)
    borders=_prop(pr,name)
    for side,size in [('top',top),('left',0),('bottom',bottom),('right',0),('insideH',0),('insideV',0)]:
        edge=ET.SubElement(borders,W+side)
        edge.set(W+'val','single' if size else 'nil')
        if size:
            edge.set(W+'sz',str(size));edge.set(W+'color','000000');edge.set(W+'space','0')


def _edit(t,width,points,right,h,outer,inner,font,styles):
    pr=_prop(t,'tblPr')
    _prop(pr,'tblW',type='dxa',w=sum(width))
    _prop(pr,'jc',val='center');_prop(pr,'tblInd',type='dxa',w=0)
    # An explicit zero can still enable separate cell borders in Word.
    _remove(pr,'tblCellSpacing')
    _prop(pr,'tblLayout',type='fixed')
    _edges(pr,'tblBorders',outer,outer)
    mar=_prop(pr,'tblCellMar')
    _remove(mar,'left','right','start','end','top','bottom')
    for k in ('top','left','bottom','right'):_prop(mar,k,type='dxa',w=80 if k in ('left','right') else 24)
    for col,w in zip(t.findall(W+'tblGrid/'+W+'gridCol'),width):col.set(W+'w',str(w))
    rows=t.findall(W+'tr')
    for i,r in enumerate(rows):
        row=_prop(r,'trPr')
        _remove(row,'tblCellSpacing','jc')
        _prop(row,'cantSplit',val=1)
        if i<h:_prop(row,'tblHeader',val=1)
        else:_remove(row,'tblHeader')
        for ht in row.findall(W+'trHeight'):
            if ht.get(W+'hRule')=='exact':ht.set(W+'hRule','atLeast')
        for j,cell in enumerate(r.findall(W+'tc')):
            tc=_prop(cell,'tcPr')
            _prop(tc,'tcW',w=width[j],type='dxa')
            _remove(tc,'tcMar','noWrap','tcFitText')
            _edges(tc,'tcBorders',outer if i==0 else 0,outer if i==len(rows)-1 else inner if i==h-1 else 0)
            for p in cell.findall(W+'p'):
                pp=_prop(p,'pPr')
                _prop(pp,'keepNext',val=int(i<h or (len(rows)<=6 and i<len(rows)-1)))
                _prop(pp,'spacing',before=0,after=0,beforeAutospacing=0,afterAutospacing=0)
                _prop(pp,'snapToGrid',val=0)
                if i<h:
                    _prop(pp,'jc',val='center')
                if font is not None:
                    styles.check(p,{"size_pt":font},apply=True)
                if i>=h and j not in points and j not in right:continue
                _remove(pp,'ind','tabs')
                _prop(pp,'ind',left=0,right=0,firstLine=0,firstLineChars=0,leftChars=0,rightChars=0)
                if i>=h and j in points and _text(p) not in GAP:
                    _prop(pp,'jc',val='left')
                    _prop(_prop(pp,'tabs'),'tab',val='decimal',pos=points[j])
                elif i>=h:_prop(pp,'jc',val='right' if _text(p) not in GAP else 'center')


def _continuation(cap, number, label):
    p=ET.Element(W+'p')
    pp=_prop(p,'pPr')
    _prop(pp,'keepNext',val=1);_prop(pp,'keepLines',val=1);_prop(pp,'pageBreakBefore',val=1)
    if cap is not None and cap.find(W+'pPr/'+W+'pStyle') is not None:
        _prop(pp,'pStyle',val=_val(cap,'pPr/pStyle'))
    _prop(pp,'ind',left=0,right=0,firstLine=0,firstLineChars=0)
    _prop(pp,'jc',val='center');_prop(pp,'outlineLvl',val=9)
    def newrun():
        r=ET.SubElement(p,W+'r');rp=_prop(r,'rPr')
        exemplar=cap.find(W+'r/'+W+'rPr') if cap is not None else None
        if exemplar is not None:
            for child in exemplar:
                if child.tag in (W+'rFonts',W+'sz',W+'b',W+'i',W+'color'):rp.append(copy.deepcopy(child))
        return r
    bookmark=''
    if cap is not None and number and not label:
        bookmark=next((x.get(W+'name') for x in cap.iter(W+'bookmarkStart') if re.fullmatch(r'ThTable\d+x*',x.get(W+'name',''))),'')
    match=CAP.match(_text(cap)) if cap is not None else None
    foreign=match and match[1].casefold() in CONTINUED
    prefix=match[1]+' ' if foreign else '续表'
    suffix=' ('+CONTINUED[match[1].casefold()]+')' if foreign else ''
    if bookmark:
        prefix_node=_prop(newrun(),'t')
        prefix_node.text=prefix
        prefix_node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
        _prop(newrun(),'fldChar',fldCharType='begin',dirty='true')
        _prop(newrun(),'instrText').text=' REF '+bookmark+r' \h '
        _prop(newrun(),'fldChar',fldCharType='separate')
        _prop(newrun(),'t').text=number
        _prop(newrun(),'fldChar',fldCharType='end')
        if suffix:
            suffix_node=_prop(newrun(),'t')
            suffix_node.text=suffix
            suffix_node.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
    else:_prop(newrun(),'t').text=label or prefix+number+suffix
    return p


def _split(t,h,breaks,cap,number,label):
    if not breaks:return [t]
    allrows=t.findall(W+'tr');base=copy.deepcopy(t)
    for r in base.findall(W+'tr'):base.remove(r)
    for r in allrows: t.remove(r)
    result=[t];bounds=[h]+[x-1 for x in breaks]+[len(allrows)]
    for i,(left,right) in enumerate(zip(bounds,bounds[1:])):
        piece=t if i==0 else copy.deepcopy(base)
        if i:result.extend([_continuation(cap,number,label),piece])
        for header in allrows[:h]:
            new=copy.deepcopy(header) if i else header
            if i:
                for n in new.iter():
                    for attr in list(n.attrib):
                        if ET.QName(attr).localname in ('paraId','textId'):del n.attrib[attr]
            piece.append(new)
        for data in allrows[left:right]:piece.append(data)
    return result

def _violations(t,width,points,right,h,outer,inner,font,styles,coverage=None):
    """Count incorrect objects by rule without treating XML order as a formatting error."""
    failed=dict(width=0,borders=0,rows=0,numbers=0,font=0)
    current=[int(x.get(W+'w','0')) for x in t.findall(W+'tblGrid/'+W+'gridCol')]
    pr=t.find(W+'tblPr')
    if pr is None or current!=width or _val(pr,'tblLayout','type')!='fixed' or _val(pr,'tblW','w')!=str(sum(width)) or _val(pr,'tblW','type')!='dxa' or _val(pr,'jc')!='center':
        failed['width']+=1
    def lines(pr,name,a,b):
        if pr is None:return False
        for k,s in (('top',a),('left',0),('bottom',b),('right',0),('insideH',0),('insideV',0)):
            line=name+'/'+k
            if s:
                if _val(pr,line)!='single' or _val(pr,line,'sz')!=str(s):return False
            elif _val(pr,line) not in ('','nil','none'):return False
        return True
    if not lines(pr,'tblBorders',outer,outer):failed['borders']+=1
    rows=t.findall(W+'tr')
    for i,r in enumerate(rows):
        if _flag(r,'trPr/tblHeader')!=(i<h) or not _flag(r,'trPr/cantSplit') or _val(r,'trPr/trHeight','hRule')=='exact':
            failed['rows']+=1
        for j,c in enumerate(r.findall(W+'tc')):
            tc=c.find(W+'tcPr')
            if not lines(tc,'tcBorders',outer if i==0 else 0,outer if i==len(rows)-1 else inner if i==h-1 else 0):
                failed['borders']+=1
            if _val(c,'tcPr/tcW','type')!='dxa' or _val(c,'tcPr/tcW','w')!=str(width[j]):failed['width']+=1
            for p in c.findall(W+'p'):
                align=_val(p,'pPr/jc')
                if _flag(p,'pPr/keepNext')!=(i<h or (len(rows)<=6 and i<len(rows)-1)) or (i<h and align!='center'):failed['rows']+=1
                if i>=h and _text(p) not in GAP:
                    # Word omits left-justification on save for paragraphs in the default style.
                    left_default=not align and not _val(p,'pPr/pStyle')
                    if j in points and ((not left_default and align not in ('left','start')) or _val(p,'pPr/tabs/tab')!='decimal' or _val(p,'pPr/tabs/tab','pos')!=str(points[j])):failed['numbers']+=1
                    elif j in right and align not in ('right','end'):failed['numbers']+=1
                if font is not None and _text(p):
                    check=styles.check(p,{"size_pt":font})[0]
                    if check.get('repairable'):
                        failed['font']+=1
                    if coverage is not None:
                        coverage.append(bool(check.get('repairable') or check['status']=='通过'))
    return failed


def _observed(t,h):
    """Surface concrete measurements rather than only counts of discrepant XML attributes."""
    rows=t.findall(W+'tr')
    grid=t.findall(W+'tblGrid/'+W+'gridCol')
    width=sum(int(c.get(W+'w','0')) for c in grid)*2.54/1440
    repeat=[str(i) for i,r in enumerate(rows,1) if _flag(r,'trPr/tblHeader')]
    cant=sum(_flag(r,'trPr/cantSplit') for r in rows)
    def border(node,path):
        v=_val(node,path)
        if not v:return '继承'
        if v in ('nil','none'):return '无'
        size=_val(node,path,'sz')
        return ('实线' if v=='single' else v)+(('%g 磅'%(int(size)/8)) if size.isdecimal() else '')
    head=rows[h-1].find(W+'tc')
    lines=[border(t,'tblPr/tblBorders/top'),border(head,'tcPr/tcBorders/bottom'),border(t,'tblPr/tblBorders/bottom')]
    tabs=sum(_val(p,'pPr/tabs/tab')=='decimal' for p in t.iter(W+'p'))
    right=sum(_val(p,'pPr/jc') in ('right','end') for p in t.iter(W+'p'))
    sizes=sorted(set(int(x.get(W+'val')) for x in t.iter(W+'sz') if x.get(W+'val','').isdecimal()))
    return dict(width='网格合计 %.2f 厘米，%s'%(width, '固定列宽' if _val(t,'tblPr/tblLayout','type')=='fixed' else '自动或继承列宽'),
                borders='表顶、表头首格下沿、表底依次为'+'、'.join(lines),
                rows='重复行号 '+('、'.join(repeat[:5]) or '无')+'，禁止跨页 %s/%s 行'%(cant,len(rows)),
                numbers='小数制表位 %s 段，右对齐 %s 段'%(tabs,right),
                font='直接字号 '+('、'.join('%g 磅'%(n/2) for n in sizes[:5]) or '未指定'))


def balanced_breaks(nrows, headers, observed, reserve_rows=2):
    """Balance observed Word page boundaries for homogeneous rows. Confirm by repagination."""
    if not (type(nrows)==type(headers)==type(reserve_rows)==int and 1<=headers<nrows and 0<=reserve_rows<=nrows):
        raise ValueError('均衡分段需提供有效总行数、表头行数和标题预留行数')
    if (not isinstance(observed,list) or not observed or
        any(type(x)!=int or not headers+2<=x<=nrows for x in observed) or
        sorted(set(observed))!=observed):
        raise ValueError('均衡分段只接受本稿 Word 校样的后续页首行号')
    if len(observed)==1:
        # With two pages, no complete interior page was measured. Only move an orphan.
        return [nrows-1] if observed[0]==nrows and nrows>=headers+4 else observed[:]
    capacity=min(b-a for a,b in zip(observed,observed[1:]))-reserve_rows
    if capacity<2:raise ValueError('实测整页数据行过少，改为逐页指定续表边界')
    remaining=nrows-observed[0]+1
    count=max(len(observed),math.ceil(remaining/capacity))
    size,extra=divmod(remaining,count)
    return [observed[0]+i*size+min(i,extra) for i in range(count)]


def _entry(t,n,cap,caption,opt,active,emit,styles):
    def report(code,actual,expected,status,detail=''):
        emit('TBL.'+code,'第%d张表'%n,str(actual),str(expected),status,detail,
             table=n,word_table=opt['_word_table'],split_count=len(breaks) if code=='split' and active else 0,anchor=caption[:40] or _text(t)[:16])
    try:
        ncol=len(t.findall(W+'tblGrid/'+W+'gridCol'))
        reason=_simple(t,ncol)
        if reason:raise ValueError(reason+'，保留原表')
        h=opt.get('headers',1)
        rows=t.findall(W+'tr')
        if type(h)!=int or not 1<=h<len(rows):raise ValueError('表头行数有误或缺少数据行')
        existing=[i for i,r in enumerate(rows,1) if _flag(r,'trPr/tblHeader')]
        if 'headers' not in opt and len(existing)>1:
            if existing!=list(range(1,len(existing)+1)) or len(existing)==len(rows):
                raise ValueError('已有表头标记不连续，请指定表头行数')
            h=len(existing)
        area=_section_width(t);width=_widths(t,opt,area)
        cells=[r.findall(W+'tc') for r in rows]
        points,right,manual=_columns(cells,width,opt,h)
        outer=_border(opt.get('outer_pt',1.5));inner=_border(opt.get('inner_pt',.75))
        font=opt.get('font_pt')
        if font is not None and not 5<=_size(font)<=48:raise ValueError('字号需在 5 至 48 磅之间')
        breaks=opt.get('split_before',[])
        if 'word_breaks' in opt:
            if 'split_before' in opt:raise ValueError('不能同时指定手动切分与均衡分段')
            breaks=balanced_breaks(len(rows),h,opt['word_breaks'],opt.get('reserve_rows',2))
        match=CAP.match(caption)
        number=match[2] if match else ''
        label=opt.get('continuation','')
        if not isinstance(breaks,list) or any(type(v)!=int or not h+2<=v<=len(rows) for v in breaks) or sorted(set(breaks))!=breaks:
            raise ValueError('续表首行编号需升序且每段至少一行数据')
        if breaks:
            if label and (not isinstance(label,str) or not re.fullmatch(r'[^\r\n]{3,82}',label) or not continuation(label)):raise ValueError('无效的续表标题')
            if not label and not number:raise ValueError('缺少原表编号，请提供续表标题')
            if continuation(caption) or (t.getnext() is not None and continuation(_text(t.getnext()))):
                raise ValueError('已有续表，不能重复拆分')
        coverage=[]
        bad=_violations(t,width,points,right,h,outer,inner,font,styles,coverage)
        if font is not None:
            held=coverage.count(False)
            if held:
                report('fontHeld',f'{held} 段含混合字号、独立样式或受保护文字','保留局部格式','待复核')
            if not coverage:
                report('fontHeld','无文字','可检查的表内文字','未实测')
        observed=_observed(t,h)
    except (TypeError,ValueError,OverflowError) as ex:
        report('scope',str(ex),'保留并逐表复核','待复核')
        return
    targets={'width':'本节内居中，固定列宽共 %.2f 厘米'%(sum(width)*2.54/1440),
             'borders':'三线表，上下 %.2f 磅、表头下 %.2f 磅'%(outer/8,inner/8),
             'rows':'重复前 %d 行表头，行内不跨页'%h}
    if points or right:
        targets['numbers']='小数点对齐列 %s，右对齐列 %s'%('、'.join(str(x+1) for x in points) or '无','、'.join(str(x+1) for x in sorted(right)) or '无')
    if font is not None and any(coverage):targets['font']='表内普通文字字号 %g 磅'%font
    if active and (any(bad.values()) or breaks):
        pieces=_split(copy.deepcopy(t),h,breaks,cap,number,label)
        for piece in pieces[::2]:
            _edit(piece,width,points,right,h,outer,inner,font,styles)
            if any(_violations(piece,width,points,right,h,outer,inner,font,styles).values()):
                raise ValueError('三线表修复后的结构检查未通过')
        data=lambda a:[[tuple((x.text or '') for x in c.iter(W+'t')) for c in row.findall(W+'tc')] for row in a.findall(W+'tr')]
        source=data(t)
        if (any(data(k)[:h]!=source[:h] for k in pieces[::2]) or
            sum((data(k)[h:] for k in pieces[::2]),[])!=source[h:]):
            raise ValueError('表头或数据发生变化，停止保存')
        for piece in pieces:t.addprevious(piece)
        t.getparent().remove(t)
    for k,expected in targets.items():
        report(k,observed[k] if bad[k] else expected,expected,
               ('已修复' if active else '待复核') if bad[k] else '通过',
               ('原有 %d 处不符'%bad[k]+('，写回后已按属性复查' if active else '')) if bad[k] else '')
    if manual:report('decimal','第 '+ '、'.join(map(str,manual))+' 列过窄','加宽后核对小数点','待复核','优先保留原数字，修复模式采用右对齐。')
    if breaks:
        report('split','共 %d 行'%len(rows),'原始第 '+ '、'.join(map(str,breaks))+' 行前插入续表标题并重复表头',
               '已修复' if active else '待复核','按本轮指定边界处理，须重新分页确认各段。')
    elif not continuation(caption):
        report('span','%d 行'%len(rows),'Word 实际行分页','未实测','有跨页时检查续表、表头及表尾。')
    return len(breaks) if active else 0


def run(parts,root,rows,options,emit):
    """Audit all eligible direct tables or a selected subset. Only apply=True edits the DOM."""
    from ..styles import Styles
    styles=Styles(parts)
    active=options.get('apply') is True
    selected=options.get('tables')
    if selected is not None and (not isinstance(selected,dict) or any(
        not isinstance(k,str) or not re.fullmatch('[1-9][0-9]*',k) or not isinstance(v,dict)
        for k,v in selected.items())):raise ValueError('tables 需要用从1开始的表号字符串映射至选项对象')
    body=list(root.find(W+'body'))
    if selected is not None and any(int(k)>sum(p.tag==W+'tbl' for p in body) for k in selected):
        raise ValueError('指定表号超出原稿范围')
    role={p:r for _,p,r,_ in rows}
    main=False;index=0;added=0
    for node in body:
        if node.tag==W+'p':
            if role.get(node)=='h1':main=True
            elif role.get(node) in ('back','zh-title','en-title','toc-title'):main=False
            continue
        if node.tag!=W+'tbl':continue
        index+=1
        if selected is not None and str(index) not in selected:continue
        opt=dict(options);opt.update((selected or {}).get(str(index),{}))
        opt['_word_table']=index+added
        p=node.getprevious()
        while p is not None and p.tag==W+'p' and not _text(p) and not any(x.tag in PROTECTED for x in p.iter()):
            p=p.getprevious()
        caption=_text(p) if p is not None and p.tag==W+'p' else ''
        titled=CAP.match(caption) and (role.get(p)=='table' or continuation(caption))
        if (not main and not opt.get('allow_unmarked')) or (not titled and selected is None):
            msg='前置页、附录或未确认的正文区' if not main else '未识别到对应表题'
            emit('TBL.scope','第%d张表'%index,msg,'确认表格用途后处理','未适用' if not main and selected is None else '待复核','本表保留原样。',table=index,word_table=index+added)
            continue
        added+=_entry(node,index,p,caption if titled else '',opt,active,emit,styles) or 0
    if not index:emit('TBL.scope','正文','无顶层表格','无需处理','未适用')


def flags(root, options, emit):
    """Edit only row flags in explicitly selected top-level tables."""
    active=options.get('apply') is True
    tables=root.find(W+'body').findall(W+'tbl')
    selected=options.get('tables',{})
    if any(int(k)>len(tables) for k in selected):
        raise ValueError('指定表号超出原稿范围')
    if not tables:
        emit('TBL.scope','正文','无顶层表格','无需处理','未适用')
    for n,t in enumerate(tables,1):
        if selected and str(n) not in selected:continue
        opt=selected.get(str(n),{})
        rows=t.findall(W+'tr')
        loc=f'第{n}张表'
        if not opt:
            heads=[str(i) for i,r in enumerate(rows,1) if _flag(r,'trPr/tblHeader')]
            cant=sum(_flag(r,'trPr/cantSplit') for r in rows)
            emit('TBL.inventory',loc,f'{len(rows)} 行，重复行 {",".join(heads) or "无"}，禁止拆行 {cant} 行',
                 '未指定表格属性','未适用','仅盘点直接行属性')
            continue
        if not rows or any(c.tag not in (W+'tblPr',W+'tblGrid',W+'tr') for c in t) or any(
                node.tag in {W+k for k in ('ins','del','moveFrom','moveTo','trPrChange','tblPrChange','permStart',
                        'permEnd','sdt','altChunk','tblpPr')} for node in t.iter()):
            emit('TBL.scope',loc,'非规则表、浮动表、修订或保护结构','保留并复核','待复核')
            continue
        if any(len(r.findall(W+'trPr'))>1 or any(len(r.findall(W+'trPr/'+W+k))>1
                   for k in ('cantSplit','tblHeader')) for r in rows):
            emit('TBL.scope',loc,'行属性重复','保留并复核','待复核')
            continue
        h=opt.get('headers',0)
        blocked=''
        if h>=len(rows):blocked='表头后须保留数据行'
        elif h and any(_val(c,'tcPr/vMerge',default='continue')!='restart' and
                    c.find(W+'tcPr/'+W+'vMerge') is not None for c in rows[h].findall(W+'tc')):
            blocked='跨表头边界纵向合并，不能安全重复表头'
        for key,tag in (('headers','tblHeader'),('cant_split','cantSplit')):
            if key not in opt:continue
            expect=f'重复前 {h} 行' if key=='headers' else ('禁止拆行' if opt[key] else '允许拆行')
            if key=='headers' and blocked:
                emit('TBL.headers',loc,blocked,expect,'待复核')
                continue
            diffs=[]
            for j,r in enumerate(rows):
                desired=j<h if key=='headers' else opt[key]
                if _flag(r,'trPr/'+tag)==desired:continue
                diffs.append(j+1)
                if active:
                    _prop(_prop(r,'trPr'),tag,val=int(desired))
                    if _flag(r,'trPr/'+tag)!=desired:raise ValueError('表格行属性写回失败')
            emit('TBL.'+key,loc,f'{len(diffs)} 行有差异' if diffs else expect,expect,
                 ('已修复' if active else '待复核') if diffs else '通过',
                 '只核对直接属性。差异行 '+str(diffs[:24]) if diffs else '只核对直接属性')
        emit('TBL.span',loc,'未读取分页','按实际页复核表头与拆行','未实测','注意超高单行、手工分页及嵌套表。',table=n)
