"""Shared WordprocessingML operations for the six native formatting modules."""
import re
from lxml import etree as E
from .tables import W, M, ORDERS, _prop
R='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
REL='{http://schemas.openxmlformats.org/package/2006/relationships}'
CT='{http://schemas.openxmlformats.org/package/2006/content-types}'
ORDERS['sectPr']='headerReference footerReference footnotePr endnotePr type pgSz pgMar paperSrc pgBorders lnNumType pgNumType cols formProt vAlign noEndnote titlePg textDirection bidi rtlGutter docGrid printerSettings sectPrChange'

def parse(data):
    root=E.fromstring(data,E.XMLParser(no_network=True,resolve_entities=False,load_dtd=False))
    if root.getroottree().docinfo.doctype:
        raise ValueError("不接受含 DTD 的文档部件")
    return root

def xml(node):
    return E.tostring(node,encoding='UTF-8',xml_declaration=True,standalone=True)

def find(node,key):
    return node.find(W+key) if node is not None else None

def value(node,key,default=''):
    obj=find(node,key)
    return obj.get(W+'val',default) if obj is not None else default

def txt(node):
    return ''.join(t.text or '' for t in node.iter(W+'t')).strip()

def key(text):
    return re.sub(r'\s+','',text).lower()

def make(node,tag,**attrs):
    if tag in ('pPr','rPr') and find(node,tag) is None:
        node.insert(0,E.Element(W+tag))
    return _prop(node,tag,**attrs)

def field(p,code,initial=None):
    for tag in ('begin','instr','separate','result','end'):
        r=E.SubElement(p,W+'r')
        if tag in ('instr','result'):
            el=E.SubElement(r,W+('instrText' if tag=='instr' else 't'))
            el.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
            el.text=' '+code+' ' if tag=='instr' else str(initial or '')
        else:
            make(r,'fldChar',fldCharType=tag)

def section_map(body):
    current=[]
    for x in body:
        if x.tag==W+'p':
            current.append(x)
            sect=find(find(x,'pPr'),'sectPr')
        elif x.tag==W+'sectPr':
            sect=x
        else:
            continue
        if sect is not None:
            yield sect,current
            current=[]
