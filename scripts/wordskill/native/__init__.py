"""Opt-in native Word operations. Only run()/validate() form the public API."""
import math
import re
from . import numbering, sections, captions, equations, tables, bibliography, native_refs
from .xmlops import W, parse
from ..conventions import CHAPTER_LABELS

# Bibliography spans refer to original character offsets. Consume them before
# caption/equation REF caches can change the length of the same sentence.
MODULES={m.__name__.split('.')[-1]:m for m in
         (numbering,sections,bibliography,captions,equations,tables)}
KEYS={
    'numbering':'mode include_unnumbered bind_heading language suffix',
    'sections':'break_before sections notes',
    'captions':'separator move targets fixed_chapters',
    'equations':'separator targets unwrap_display number_unlabelled fixed_chapters',
    'tables':'mode tables',
    'bibliography':'native ascii punctuation paragraphs spans exclude_spans order style'
}
FLAGS='apply include_unnumbered bind_heading unwrap_display number_unlabelled native ascii punctuation'.split()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def check_keys(obj,keys,name):
    require(isinstance(obj,dict),name+' 应为对象')
    extra=set(obj)-set(keys.split())
    require(not extra,name+' 不支持 '+str(sorted(map(str,extra))))

def numbered(obj,name):
    require(isinstance(obj,dict) and all(isinstance(k,str) and re.fullmatch('[1-9][0-9]*',k)
            and isinstance(v,dict) and (v or name=='三线表') for k,v in obj.items()),name+' 须以从 1 开始的数字字符串映射至非空对象')

def indices(ids,name):
    require(isinstance(ids,list) and all(type(i)==int and i>0 for i in ids)
            and len(set(ids))==len(ids),name+' 应为不重复的正整数数组')

def num(v,lower=0.01,upper=1000):
    return type(v) in (int,float) and lower<=v<=upper and math.isfinite(v)

def section_options(opt):
    indices(opt.get('break_before',[]),'break_before')
    if 'notes' in opt:
        note=opt['notes']
        check_keys(note,'font_pt east_asia latin','notes')
        for key,val in note.items():
            require(num(val,1,400) if key=='font_pt' else isinstance(val,str) and val.strip(),'注释字号或字体无效')
    numbered(opt.get('sections',{}),'sections')
    for obj in opt.get('sections',{}).values():
        check_keys(obj,'size_cm margins_cm orientation page_format start header even_header first_header footer_page even_footer_page first_footer_page','分节')
        if 'size_cm' in obj:
            size=obj['size_cm']
            require(isinstance(size,list) and len(size)==2 and all(num(i,1,55.87) for i in size),'size_cm 应为纸张宽高')
        if 'margins_cm' in obj:
            mar=obj['margins_cm']
            check_keys(mar,'left right top bottom header footer gutter','margins_cm')
            require(mar and all(num(i,0,55) for i in mar.values()),'边距数值无效')
        require(obj.get('orientation','portrait') in ('portrait','landscape'),'方向无效')
        require(obj.get('page_format','decimal') in ('decimal','lowerRoman','upperRoman','lowerLetter','upperLetter','chineseCounting'),'页码格式无效')
        if obj.get('start') is not None:
            require(type(obj['start'])==int and 0<=obj['start']<=32767,'页码起点无效')
        for k,v in obj.items():
            if k.endswith('header'):require(isinstance(v,str) and bool(v.strip()) and '\n' not in v and '\r' not in v,'页眉须为单行文字')
            if k.endswith('footer_page'):require(v is True,'页码域只支持显式开启')

def table_options(opt):
    mode=opt.get('mode','flags')
    require(mode in ('flags','three_line'),'tables.mode 应为 flags 或 three_line')
    numbered(opt.get('tables',{}),'tables' if mode=='flags' else '三线表')
    require(opt.get('tables') or (not opt.get('apply') and mode=='flags'),'须显式选择表号')
    for obj in opt.get('tables',{}).values():
        if mode=='flags':
            check_keys(obj,'headers cant_split','表格行属性')
            if 'cant_split' in obj:require(type(obj['cant_split'])==bool,'cant_split 应为布尔值')
        else:
            check_keys(obj,'headers decimal right width_cm widths font_pt outer_pt inner_pt split_before word_breaks reserve_rows continuation allow_unmarked','三线表')
            for k in ('decimal','right','split_before','word_breaks'):
                if k in obj:indices(obj[k],k)
            for k in ('outer_pt','inner_pt','font_pt','width_cm'):
                if k in obj:require(num(obj[k]),k+' 应为正数')
            if 'widths' in obj:require(isinstance(obj['widths'],list) and obj['widths'] and all(num(v,0.0001,1e6) for v in obj['widths']),'列宽比例无效')
            if 'allow_unmarked' in obj:require(type(obj['allow_unmarked'])==bool,'allow_unmarked 应为布尔值')
            if 'reserve_rows' in obj:require('word_breaks' in obj and type(obj['reserve_rows'])==int and obj['reserve_rows']>=0,'预留行数无效或缺少 word_breaks')
            if 'continuation' in obj:require(isinstance(obj['continuation'],str) and obj.get('split_before',obj.get('word_breaks')),'续表标题缺少拆分位置')
            require(not ('word_breaks' in obj and 'split_before' in obj),'不能同时指定两套分段规则')
        if 'headers' in obj:require(type(obj['headers'])==int and obj['headers']>=int(mode!='flags'),'headers 表头行数无效')

def validate(options):
    check_keys(options,' '.join(MODULES),'native')
    for name,opt in options.items():
        check_keys(opt,'apply '+KEYS[name],name)
        for k in FLAGS:
            if k in opt:require(type(opt[k])==bool,k+' 应为布尔值')
        if name=='numbering':
            require(opt.get('mode','decimal') in ('decimal','chapter'),'numbering.mode 仅允许 decimal 或 chapter')
            require(not opt.get('apply') or 'mode' in opt,'转换标题时须明确选择 numbering.mode')
            if 'language' in opt or 'suffix' in opt:
                require(opt.get('mode')=='chapter' and opt.get('language') in tuple(CHAPTER_LABELS),
                        '外文章号须指定 chapter 模式和 en/de/fr/es/it 语言')
                require(opt.get('suffix','') in ('',':','.'),'章号后缀仅允许空串、冒号或句点')
        elif name=='tables':table_options(opt)
        elif name=='sections':section_options(opt)
        elif name=='bibliography':
            require(opt.get('style','default') in ('default','numeric'),'未知文献检查体例')
            require(opt.get('style')!='numeric' or not (opt.get('ascii') or opt.get('punctuation')),
                    'numeric 仅检查数字引用，不更改著录标点')
            require(opt.get('order','keep') in ('keep','first'),'无效书目顺序')
            if opt.get('native') or 'paragraphs' in opt or 'spans' in opt:
                native_refs.normalize_selection(opt.get('paragraphs',[]),opt.get('spans',{}))
            if 'exclude_spans' in opt:native_refs.normalize_selection([],opt['exclude_spans'])
        else:
            require(opt.get('separator','-') in ('-','.'),'章内编号分隔符仅支持 - 或 .')
            if 'fixed_chapters' in opt:
                fixed=opt['fixed_chapters']
                require(isinstance(fixed,dict) and fixed and all(
                    isinstance(k,str) and re.fullmatch('[1-9][0-9]{0,8}',k)
                    and type(v)==int and 1<=v<=999 for k,v in fixed.items())
                    and len(set(fixed.values()))==len(fixed),
                    'fixed_chapters 需要一级标题段号和互不重复的正整数章号')
            indices(opt.get('move',[]),'move')
            obj=opt.get('targets',{})
            require(isinstance(obj,dict) and all(isinstance(k,str) and re.fullmatch('[1-9][0-9]*:.+',k) and type(v)==int and v>0 for k,v in obj.items()),'targets 键为 段号:原提及，值为目标段号')

def _dynamic_chapters(rows, options):
    """Source headings needed for STYLEREF after conversion and section splits."""
    sec = options.get("sections",{})
    breaks = set(sec.get("break_before",())) if sec.get("apply") else set()
    headers = {int(n) for n,spec in sec.get("sections",{}).items()
               if sec.get("apply") and any(k.endswith("header") and v=="{chapter}" for k,v in spec.items())}
    needed = set()
    chapter = None
    section = 1
    for i,p,role,_ in rows:
        prev = p.getprevious()
        if i in breaks and prev is not None and prev.find(W+"pPr/"+W+"sectPr") is None:
            section += 1
        if role=="h1":
            chapter=i
            if section in headers:
                needed.add(i)
        elif role=="back":
            chapter=None
        elif chapter is not None:
            if role in ("figure","table") and options.get("captions",{}).get("apply"):
                needed.add(chapter)
            if role=="equation" and options.get("equations",{}).get("apply"):
                needed.add(chapter)
        if p.find(W+"pPr/"+W+"sectPr") is not None:
            section += 1
    return needed


def run(parts,root,rows,options,apply=False):
    """Dispatch in dependency order. Callers must save to a new package only on success."""
    validate(options)
    records=[]
    rows=list(rows)
    for opts in options.values():
        if 'fixed_chapters' in opts:
            headings={str(i) for i,_,role,_ in rows if role=='h1'}
            require(set(opts['fixed_chapters'])<=headings,'fixed_chapters 须对应本稿一级标题段号')
    locked=False
    if apply is True and any(opt.get('apply') for opt in options.values()):
        locked=any(next(root.iter(W+tag),None) is not None for tag in
                   ('ins','del','moveFrom','moveTo','pPrChange','rPrChange','sectPrChange','altChunk','permStart'))
        if 'word/settings.xml' in parts:
            cfg=parse(parts['word/settings.xml'])
            locked|=any(cfg.find(W+x) is not None for x in ('documentProtection','trackRevisions'))
        locked|=any(k.lower().startswith(('_xmlsignatures/','word/activex/')) or
                    k.lower().endswith('vbaproject.bin') for k in parts)
    for name,mod in MODULES.items():
        if name not in options:continue
        def emit(code,location,actual,expected,status,detail='',**meta):
            records.append(dict(module=name,code=code,location=str(location),actual=str(actual),
                                expected=str(expected),status=status,detail=str(detail),**meta))
        before=len(records)
        opts=dict(options[name])
        write=apply is True and opts.get('apply') is True
        if write and locked:
            emit('native.protected','文档','检测到修订、保护或活动部件','保留原文','待复核','本专项仅检查')
        opts['apply']=write and not locked
        if name=='tables' and opts.get('mode','flags')=='flags':
            tables.flags(root,opts,emit)
        elif name=='numbering' and opts['apply']:
            # A punctuation suffix leaks into Writer STYLEREF results. Only
            # separate it when creating a new list with dependent numbers.
            linked=any(options.get(k,{}).get('apply') for k in ('captions','equations'))
            numbering.run(parts,root,rows,opts,emit,dynamic_chapters=_dynamic_chapters(rows,options),
                          linked_numbers=linked)
        else:
            mod.run(parts,root,rows,opts,emit)
        if len(records)==before:emit(name+'.scope','文档','无适用对象','核对授权范围','未适用')
    return records


def recheck(options,changes):
    """Build an inspection plan for the saved copy, discarding input-only coordinates."""
    from copy import deepcopy
    plan=deepcopy(options)
    for opt in plan.values():
        opt['apply']=False
    for name,keys in (('sections',('break_before',)),('captions',('move','targets','fixed_chapters')),
                      ('equations',('targets','fixed_chapters')),('bibliography',('native','paragraphs','spans','exclude_spans'))):
        for key in keys:plan.get(name,{}).pop(key,None)
    tbl=plan.get('tables',{})
    if tbl.get('mode')=='three_line':
        by_old={rec['table']:rec['split_count'] for rec in changes if rec.get('code')=='TBL.split'
                and rec.get('status')=='已修复'}
        remap={}
        offset=0
        for key,cfg in sorted(tbl['tables'].items(),key=lambda kv:int(kv[0])):
            for k in ('split_before','word_breaks','reserve_rows','continuation'):cfg.pop(k,None)
            extra=by_old.get(int(key),0)
            for j in range(extra+1):remap[str(int(key)+offset+j)]=dict(cfg)
            offset+=extra
        tbl['tables']=remap
    validate(plan)
    return plan
