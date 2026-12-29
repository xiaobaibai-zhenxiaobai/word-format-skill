"""Local, read-only handoff and reference checks for independent final proofs."""
from pathlib import Path
from . import number_labels, report, storage
from .conventions import caption_sentence, continuation
from .native import captions, equations
from .native.field_utils import W, raw

_UNRESOLVED = frozenset(('不符合','待复核','未实测'))


def prior(source, digest, specified=None):
    """A previous check can restrict delivery. It can never grant approval."""
    path=Path(specified) if specified else source.with_name('report.json')
    if not specified and (source.name.casefold()!='formatted.docx' or not path.exists()):
        return []
    invalid='上一步报告与本稿不匹配，须用同一副本复核。'
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError(invalid)
        data=storage.load_json(path)
        meta=data['meta']
        if meta['复查文件 SHA-256']!=digest:
            raise ValueError(invalid)
        rows=data['checks']
        if not isinstance(rows,list) or not all(isinstance(r,dict) and
                r.get('status') in report.ORDER and isinstance(r.get('code'),str) for r in rows):
            raise ValueError(invalid)
        task=meta['任务']
        if task=='finish':
            # This pass measures the layout again. Still carry unresolved edit
            # decisions, even through a DOCX/PDF pair or an image-only repair.
            rows=[r for r in rows if r['code']=='QA.prior_review']
        elif task not in ('apply','audit','fill','math'):
            if specified:
                raise ValueError(invalid)
            return []
        pending=[r for r in rows if r['status'] in _UNRESOLVED]
        if not pending and (task=='finish' or (rows and data['verdict']=='范围内通过'
                and report.status_of(rows)=='范围内通过' and not data.get('warning_codes'))):
            return []
        counts=dict(failed=sum(r['status']=='不符合' for r in pending),
                    review=sum(r['status']=='待复核' for r in pending),
                    untested=sum(r['status']=='未实测' for r in pending))
        detail='上一步有未解决的项目。请查看原报告，在相同范围复核后再交付。'
    except (TypeError,AttributeError,KeyError,OSError,ValueError,RecursionError) as error:
        if specified:
            raise ValueError(invalid+' Expected a matching source report.') from error
        counts={'unverified':1}
        detail=invalid
    status='不符合' if counts.get('failed') else '待复核'
    return [report.record('scope','QA.prior_review','DOCX',status,counts,
                          'resolve prior findings',detail)]


def references(root,rows):
    """Detect mentions outside the set of fields that the renderer can count.

    Only scan documents with skill-generated targets. Do not infer that a
    missing reference count is itself a defect. Do not export manuscript text.
    """
    names=number_labels.capture(root)
    if not names:
        return []
    kinds={kind for kind in ('Table','Fig','Eq') if any(n.startswith('Th'+kind) for n in names)}
    findings=[]
    for i,p,role,_ in rows:
        text=raw(p)
        if not text or role in ('toc','ref','skip','back') or continuation(text.strip()):
            continue
        own=[n.get(W+'name') for n in p.iter(W+'bookmarkStart') if n.get(W+'name') in names]
        if own and any(n.startswith(('ThTable','ThFig')) for n in own) and caption_sentence(text):
            findings.append(report.record('captions','QA.caption_role',f'段 {i}','待复核',
                len(own),'check caption role','说明句含题注编号域，请核实对象位置和正文角色。'))
        spans=number_labels.linked_spans(p)
        groups=list(number_labels.unbound_groups(p,text,kinds,spans))
        grouped={span for group in groups for span in group}
        missing=len(groups)
        for pattern in (captions.REF,equations.REF):
            for m in pattern.finditer(text):
                kind=captions.kind(m['label']) if pattern is captions.REF else 'Eq'
                if m.span('number') in grouped:
                    continue
                link=spans.get(m.span('number'))
                if link:
                    if not link.startswith('Th'+kind):
                        missing+=1
                    continue
                if kind not in kinds:
                    continue
                if pattern is captions.REF:
                    if not text[:m.start()].strip() and (own or role in ('figure','table')):
                        continue
                    if captions.GROUP.match(text[m.end():]):
                        missing+=1
                        continue
                    if captions.context_check(text[:m.start()],text[m.end():],m.group(),False):
                        continue
                missing+=1
        if missing:
            findings.append(report.record('compatibility','QA.unbound_references',f'段 {i}',
                '待复核',missing,'matching REF targets',
                '发现未绑定或类型不符的图表、公式引用，请比对正文与对应编号。'))
    return findings
