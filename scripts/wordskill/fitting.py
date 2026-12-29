"""Conservative, opt-in downscaling of standalone DrawingML images."""
from .package import W,R
from . import report,review
from .review import WP,A,EMU_TWIP
from .native.field_utils import spanning_fields


def _available(p,geo,styles):
    if geo.get("columns",1)!=1 or not all(k in geo for k in ("w","left","right","h","top","bottom")):
        return None
    if min(geo.values())<0 or styles.incomplete(p) or styles.list_info(p):
        return None
    for pr in styles.paragraph_properties(p):
        if pr is None:
            continue
        if any(pr.find(W+k) is not None for k in ("framePr","textDirection","bidi","mirrorIndents")):
            return None
        ind=pr.find(W+"ind")
        if ind is not None and any(tag.endswith(("Chars","}start","}end")) and val!="0"
                                   for tag,val in ind.attrib.items()):
            return None
    settings=styles.sample(p)
    width=geo["w"]-geo["left"]-geo["right"]-geo.get("gutter",0)
    height=geo["h"]-geo["top"]-geo["bottom"]
    width-=sum(max(0,round(settings.get(k,0)*12700)) for k in ("left_pt","right_pt","first_line_pt"))
    height-=sum(max(0,round(settings.get(k,0)*12700)) for k in ("before_pt","after_pt"))
    # Reserve one line for the paragraph mark and baseline descent.
    height-=round(max(12,settings.get("size_pt",0))*12700)
    return (width,height) if min(width,height)>0 else None


def _sizes(p):
    items=list(p.iter(WP+"inline"))
    if len(items)!=1:
        return None
    inline=items[0]
    extent=inline.find(WP+"extent")
    if extent is None:
        return None
    try:
        cx,cy=(int(extent.get(k,"0")) for k in ("cx","cy"))
    except ValueError:
        return None
    if not (0<cx<10**13 and 0<cy<10**13):
        return None
    return inline,extent,cx,cy


def _proportional(inline,extent,cx,cy,maximum):
    if maximum is None:
        return None
    transforms=list(inline.iter(A+"xfrm"))
    blips=list(inline.iter(A+"blip"))
    if (len(transforms)!=1 or len(blips)!=1 or blips[0].get(R+"link") or not blips[0].get(R+"embed")
            or transforms[0].get("rot","0")!="0"
            or any(n.attrib for n in inline.iter(A+"srcRect"))
            or any(n.tag in (A+"effectDag",A+"effectLst") and len(n) for n in inline.iter())):
        return None
    graphic=transforms[0].find(A+"ext")
    if graphic is None or any(graphic.get(k)!=extent.get(k) for k in ("cx","cy")):
        return None
    # Work in EMU and round down to an integral twip to avoid an extra pixel.
    w,h=(n//EMU_TWIP*EMU_TWIP for n in maximum)
    ratio=min(w/cx,h/cy)
    x,y=int(cx*ratio),int(cy*ratio)
    if ratio>=1 or min(x,y)<EMU_TWIP:
        return None
    for node in (graphic,extent):
        node.set("cx",str(x))
        node.set("cy",str(y))
    return (x,y)


def fit(root,rows,styles):
    from .delivery import _simple_image
    containers=review._containers(root,rows)
    protected=spanning_fields(root)
    records=[]
    for i,p,role,_ in rows:
        if not any(True for _ in p.iter(WP+"inline",WP+"anchor")):
            continue
        sizes=_sizes(p)
        limits=_available(p,containers.get(p,("",{}))[1],styles)
        if sizes and limits and sizes[2]<=limits[0] and sizes[3]<=limits[1]:
            continue
        safe=(role=="image" and p not in protected and _simple_image(p)
              and not any(True for _ in p.iter(W+"tab",W+"sym",W+"cr",review.MC+"AlternateContent")))
        new=_proportional(*sizes,limits) if safe and sizes else None
        if new:
            records.append(report.record("review","IMG.fit",f"段 {i}","已修复",list(sizes[2:]),list(new),
                "按节版心和缩进等比缩小独立图片，保留原始媒体。尺寸单位为 EMU。"))
        else:
            records.append(report.record("review","IMG.skipped",f"段 {i}","待复核",
                "protected or uncertain","standalone image",
                "无法安全推定图片空间或变换方式，保留原尺寸。"))
    return records
