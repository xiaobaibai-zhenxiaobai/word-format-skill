"""Immutable, portable rule bundles with provenance and separate evidence."""
from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import file_digest
import json
import re
from pathlib import Path
import shutil
import tempfile

from . import layout, attributes
from .package import sha, W
from .roles import LOCKED, role_ok
from .styles import validate_rule
from .native import validate

NATIVE = ("numbering","sections","captions","equations","tables","bibliography")
KINDS = ("thesis","course","business","paper","generic")
SCHEMA = "word-format/1"


def load_json(path):
    path = Path(path)
    if path.stat().st_size > 64 << 20:
        raise ValueError("配置大于 64 MiB")
    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError("配置键重复 "+k)
            result[k] = v
        return result
    def invalid(value):
        raise ValueError("非法 JSON 数值 "+value)
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique, parse_constant=invalid)


def dump(path, value):
    with Path(path).open("x",encoding="utf-8",newline="\n") as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write("\n")


@contextmanager
def fresh_dir(path):
    """Publish a completed job, never overlay an existing directory."""
    path = Path(path).absolute()
    if path.exists() or path.is_symlink():
        raise ValueError("目标已存在，请换新目录或版本号")
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".wordskill-",dir=path.parent))
    try:
        yield tmp
        # Use an ordinary sibling directory to inherit the parent ACL on Windows.
        # A failed copy or cancellation must never expose a partial job at path.
        ready = tmp.with_name(tmp.name+"-ready")
        ready.mkdir(exist_ok=False)
        try:
            for item in tmp.iterdir():
                with item.open("rb") as src, (ready/item.name).open("xb") as dest:
                    shutil.copyfileobj(src,dest)
                with item.open("rb") as src, (ready/item.name).open("rb") as dest:
                    if file_digest(src,"sha256").digest()!=file_digest(dest,"sha256").digest():
                        raise OSError("输出副本校验不一致，未交付结果")
            if path.exists() or path.is_symlink():
                raise FileExistsError("目标已由其他任务创建，请换新目录")
            ready.rename(path)
        finally:
            if ready.exists():
                shutil.rmtree(ready,ignore_errors=True)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)


def safe_component(value):
    if (not isinstance(value,str) or not re.fullmatch(r"[\w-][\w. -]{0,79}",value)
            or value.endswith(("."," ")) or re.match(r"(?i)^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)",value)):
        raise ValueError("模板名称或版本非法，请使用中英文、数字、下划线或连字符")
    return value


def bundle_dir(library, name, version):
    base = Path(library).resolve()
    folder = base/safe_component(name)/safe_component(version)
    if not folder.resolve().is_relative_to(base):
        raise ValueError("模板目录指向库外")
    return folder


def inspect(root, styles, rows, notes, digest):
    def properties(p,role):
        if role in LOCKED:
            return {}
        result=styles.sample(p)
        if role in ("body","en","zh") and styles.mixed_layout(p):
            from .stylevalues import RUN_KEYS
            result={k:v for k,v in result.items() if k in RUN_KEYS}
        return result
    return dict(source_sha256=digest,paragraphs=[
        dict(id=i,role=r,style=name,properties=properties(p,r))
        for i,p,r,name in rows],
        sections=[layout.sample(s) for s in layout.sections(root)],
        tables=[dict(id=i,rows=len(tb.findall(W+"tr")),nested=bool(tb.findall(".//"+W+"tbl")) )
                for i,tb in enumerate(root.find(W+"body").findall(W+"tbl"),1)],
        review=[dict(id=i,reason=reason) for i,reason in notes])


def learn(view, name, version, kind, selection=None):
    grouped = defaultdict(list)
    for item in view["paragraphs"]:
        if item["role"] not in LOCKED:
            grouped[item["role"]].append(item)
    if selection is not None:
        if (not isinstance(selection,dict) or set(selection)!={"source_sha256","roles"}
                or selection["source_sha256"]!=view["source_sha256"]
                or not isinstance(selection["roles"],dict) or not selection["roles"]):
            raise ValueError("--samples 必须来自同一模板的 inspect，且 roles 非空")
        for role, ids in selection["roles"].items():
            if (not isinstance(ids,list) or not ids or any(type(n)!=int or n<=0 for n in ids)
                    or len(set(ids))!=len(ids)):
                raise ValueError("--samples 每个角色须指定不重复的正整数段号")
            available = {x["id"]:x for x in grouped.get(role,[]) if type(x["id"])==int}
            if set(ids)-available.keys() or any(not available[n]["properties"] for n in ids):
                raise ValueError("--samples 段号未匹配角色、受保护或无可用属性，请先检查映射")
            grouped[role] = [available[n] for n in ids]
    roles = {}
    evidence = {}
    conflicts = []
    for role, items in grouped.items():
        props = {}
        evidence[role] = {"samples":len(items),"attributes":{}}
        if selection is not None and role in selection["roles"]:
            evidence[role]["selected_ids"] = selection["roles"][role]
        for k in sorted(set().union(*(i["properties"] for i in items))):
            # Canonical keys allow nested border dictionaries and tab lists.
            def token(i):
                return json.dumps(i["properties"].get(k), sort_keys=True, allow_nan=False)
            counts = Counter(token(i) for i in items)
            values = [dict(value=json.loads(v),count=n) for v,n in counts.items()]
            evidence[role]["attributes"][k] = values
            if len(counts)==1 and "null" not in counts:
                props[k] = values[0]["value"]
            else:
                examples = defaultdict(list)
                for item in items:
                    ids = examples[token(item)]
                    if len(ids)<5 and "id" in item:
                        ids.append(item["id"])
                evidence[role].setdefault("conflict_examples",{})[k] = [
                    dict(value=json.loads(v),ids=ids) for v,ids in examples.items()]
                conflicts.append(dict(role=role,attribute=k,values=values))
        # Equal twips do not resolve a disagreement about exact vs minimum.
        if "line_rule" in evidence[role]["attributes"] and "line_rule" not in props:
            props.pop("line_pt", None)
            props.pop("line_multiple", None)
        if props:
            roles[role] = props
    sections = view["sections"]
    pages = {}
    for i, page in enumerate(sections,1):
        try:
            layout.validate_page(page)
            pages[str(i)] = page
        except ValueError:
            conflicts.append(dict(role="page",attribute=str(i),values=[dict(value="非常规页面尺寸或边距",count=1)]))
            pages[str(i)] = {}
    if pages and not any(pages.values()):
        pages = {}
    profile = dict(schema=SCHEMA,name=name,version=version,kind=kind,
                   source_sha256=view["source_sha256"],roles=roles,pages=pages,
                   required=[],native={},conflicts=conflicts,history=[],review=view["review"])
    if "inventory" in view:
        profile["inventory"] = view["inventory"]
        evidence["_inventory"] = view["inventory"]
    return profile,evidence


def override(profile, patch):
    allowed = {"roles","required","pages","native","focus","note"}
    if not isinstance(patch,dict) or set(patch)-allowed:
        raise ValueError("规则补丁仅允许 roles、required、pages、native、focus 和 note")
    if "focus" in patch:
        from .focus import KEYS as FOCUS_KEYS
        if not isinstance(patch["focus"],dict) or not patch["focus"]:
            raise ValueError("focus 应为对象 / Expected focus object")
        for name,props in patch["focus"].items():
            if props is None:
                profile.setdefault("focus",{}).pop(name,None)
            elif isinstance(props,dict):
                if not props or props.keys()-FOCUS_KEYS:
                    raise ValueError("选区属性为空或未定义 / Invalid focus keys")
                for key,value in props.items():
                    rule = profile.setdefault("focus",{}).setdefault(name,{})
                    if value is None:
                        rule.pop(key,None)
                    else:
                        rule[key] = value
                if not profile.get("focus",{}).get(name):
                    profile.get("focus",{}).pop(name,None)
            else:
                raise ValueError("选区规则应为对象 / Expected focus rule")
        if not profile.get("focus"):
            profile.pop("focus",None)
    if not isinstance(patch.get("roles",{}),dict):
        raise ValueError("roles 应为对象")
    for role, props in patch.get("roles",{}).items():
        if not role_ok(role) or role in LOCKED or not (props is None or isinstance(props,dict)):
            raise ValueError("无效或受保护的角色 "+str(role))
        if (props and any(props.get(k) is not None for k in ("line_pt","line_multiple"))
                and not props.get("line_rule") and any(c["role"]==role and c["attribute"]=="line_rule"
                                                       for c in profile["conflicts"])):
            raise ValueError(f"{role} 行距模式有冲突，请同时提供 line_rule 和行距值")
        rule = profile["roles"].setdefault(role,{})
        for key, val in (props or {}).items():
            if val is None:
                from .styles import STYLE_KEYS
                if key not in STYLE_KEYS:
                    raise ValueError("未知属性 "+key)
                rule.pop(key,None)
            else:
                rule[key] = val
        if props is None or not rule:
            profile["roles"].pop(role)
        profile["conflicts"] = [c for c in profile["conflicts"] if not (
            c["role"]==role and (props is None or c["attribute"] in props))]
    for k in ("required","pages","native"):
        if k in patch:
            profile[k] = patch[k]
            if k=="pages":
                profile["conflicts"] = [c for c in profile["conflicts"] if c["role"]!="page"]
    profile["history"].append({"version":profile["version"],"patch":patch})
    validate_profile(profile)


def validate_profile(p):
    if not isinstance(p,dict) or p.get("schema")!=SCHEMA or p.get("kind") not in KINDS:
        raise ValueError("格式库版本或文档类型不匹配")
    safe_component(p["name"])
    safe_component(p["version"])
    if not isinstance(p["roles"],dict) or not isinstance(p["pages"],dict):
        raise ValueError("roles、pages 必须为对象")
    for k,rule in p["roles"].items():
        if not role_ok(k) or k in LOCKED:
            raise ValueError("未知或受保护的角色 "+k)
        validate_rule(rule)
        if rule.keys() & attributes.CELL.keys() and not re.fullmatch(r"custom-t[1-9]\d*-(head|body)", k):
            raise ValueError("单元格规则只允许用于 --cells 指定的表格角色")
    if set(p["pages"]) not in ({"all"},{str(i+1) for i in range(len(p["pages"]))}):
        raise ValueError("页规则必须使用 all 或从 1 开始的连续节号")
    for rule in p["pages"].values():
        layout.validate_page(rule)
    if not isinstance(p["required"],list) or not all(role_ok(k) and k!="skip" for k in p["required"]):
        raise ValueError("required 应为必要角色列表")
    if "inventory" in p:
        from .coverage import validate_inventory
        validate_inventory(p["inventory"])
    validate(p["native"])
    if any("fixed_chapters" in options for options in p["native"].values()):
        raise ValueError("fixed_chapters 不可存入通用模板 / Keep fixed_chapters in a document-bound native plan.")
    if "focus" in p:
        if p["roles"] or p["pages"] or p["required"] or p["native"]:
            raise ValueError("选区规则不能混用整稿规则 / Focus rules require a standalone profile")
        from .focus import validate as check_focus
        check_focus(p["focus"])


def save(folder, profile, evidence):
    validate_profile(profile)
    with fresh_dir(folder) as temp:
        dump(temp/"profile.json",profile)
        dump(temp/"evidence.json",evidence)
        dump(temp/"manifest.json",{k:sha((temp/k).read_bytes()) for k in ("profile.json","evidence.json")})


def load_bundle(path):
    path = Path(path)
    if path.is_dir():
        path = path/"profile.json"
    if path.name!="profile.json":
        raise ValueError("请指向版本目录或其中的 profile.json")
    manifest = load_json(path.parent/"manifest.json")
    for k in ("profile.json","evidence.json"):
        if sha((path.parent/k).read_bytes())!=manifest[k]:
            raise ValueError("模板摘要不匹配，请恢复原版本并用 revise 派生新版本")
    p = load_json(path)
    validate_profile(p)
    # Older bundles can contain a consensus value with a disputed mode.
    # Keep the on-disk evidence and manifest intact.
    for conflict in p["conflicts"]:
        if conflict["attribute"] == "line_rule":
            rule = p["roles"].get(conflict["role"], {})
            rule.pop("line_pt", None)
            rule.pop("line_multiple", None)
            if not rule:
                p["roles"].pop(conflict["role"], None)
    return p,load_json(path.parent/"evidence.json"),manifest["profile.json"]


def diff(left,right):
    def flatten(p):
        return {"/".join((g,r,k)):v for g in ("roles","pages","focus")
                for r,d in p.get(g,{}).items() for k,v in d.items()} | {
                    "native/"+r:v for r,v in p["native"].items()} | {
                    "conflicts/"+c["role"]+"/"+c["attribute"]:c["values"]
                    for c in p["conflicts"]} | {"required":p["required"],"kind":p["kind"],
                                               "inventory":p.get("inventory")}
    a,b = flatten(left),flatten(right)
    return [{"property":k,"before":a.get(k),"after":b.get(k)}
            for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]
