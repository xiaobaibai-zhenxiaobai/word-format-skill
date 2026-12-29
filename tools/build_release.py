"""Build a reproducible source-only archive. No uploads or dependency bundling."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import stat
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

# Update this explicit inventory only after reviewing the added files.
FILES = tuple("""
.gitignore
CHANGELOG.md
FEEDBACK.md
INSTALL.en.md
INSTALL.md
KNOWN_ISSUES.md
LICENSE
README.en.md
README.md
RELEASE.md
SECURITY.md
SKILL.md
agents/openai.yaml
examples/extended_demo.py
examples/focus_demo.py
examples/fraction.mml
examples/make_demo.py
examples/math_probe.py
examples/revision.json
examples/roles.json
examples/table-flags.json
references/advanced.md
references/coverage.md
references/delivery.md
references/focus.md
references/pairs.md
references/mathinput.md
references/native.md
references/profiles.md
references/portable.md
references/proof.md
references/styles.md
requirements-full.txt
requirements.txt
scripts/main.py
scripts/wordskill/__init__.py
scripts/wordskill/attributes.py
scripts/wordskill/blocks.py
scripts/wordskill/conventions.py
scripts/wordskill/coverage.py
scripts/wordskill/delivery.py
scripts/wordskill/toc.py
scripts/wordskill/folio.py
scripts/wordskill/libreoffice.py
scripts/wordskill/uno_worker.py
scripts/wordskill/engine.py
scripts/wordskill/guidance.py
scripts/wordskill/uno_probe.py
scripts/wordskill/focus.py
scripts/wordskill/fitting.py
scripts/wordskill/selected_tables.py
scripts/wordskill/selected_options.py
scripts/wordskill/selected_text.py
scripts/wordskill/layout.py
scripts/wordskill/mathinput.py
scripts/wordskill/number_labels.py
scripts/wordskill/native/__init__.py
scripts/wordskill/native/bibliography.py
scripts/wordskill/native/captions.py
scripts/wordskill/native/equations.py
scripts/wordskill/native/field_utils.py
scripts/wordskill/native/native_refs.py
scripts/wordskill/native/numbering.py
scripts/wordskill/native/ref_audit.py
scripts/wordskill/native/sections.py
scripts/wordskill/native/tables.py
scripts/wordskill/native/xmlops.py
scripts/wordskill/package.py
scripts/wordskill/pairs.py
scripts/wordskill/portability.py
scripts/wordskill/proof.py
scripts/wordskill/render_word.ps1
scripts/wordskill/quality.py
scripts/wordskill/report.py
scripts/wordskill/report_en.py
scripts/wordskill/review.py
scripts/wordskill/roles.py
scripts/wordskill/storage.py
scripts/wordskill/structure.py
scripts/wordskill/styles.py
scripts/wordskill/stylevalues.py
tests/test_boundaries.py
tests/test_candidate.py
tests/test_candidate_review.py
tests/test_caption_safety.py
tests/test_delivery_chain.py
tests/test_coverage.py
tests/test_delivery.py
tests/test_final_review.py
tests/test_finish.py
tests/test_focus.py
tests/test_guide_and_proof.py
tests/test_extended.py
tests/test_interop.py
tests/test_layout_protection.py
tests/test_inheritance.py
tests/test_interactions.py
tests/test_international.py
tests/test_mathinput.py
tests/test_native_api.py
tests/test_native_bibliography.py
tests/test_native_fields.py
tests/test_native_tables.py
tests/test_number_labels.py
tests/test_pairs.py
tests/test_proof.py
tests/test_portable.py
tests/test_reacceptance.py
tests/test_release.py
tests/test_review.py
tests/test_structure.py
tests/test_styles.py
tests/test_worker.py
tests/test_workflow.py
tools/build_release.py
tools/check_extended.py
tools/check_rounds.py
tools/feedback.py
""".split())

# Digest of the reviewed MIT text including its attribution, ignoring whitespace.
# Any change to the notice or terms needs a new attribution and license review.
LICENSE_DIGEST = "d36e7ed7ed22347bea7b74ea19081e34ab03aef7411444d76db74ee81d48bfa7"

SENSITIVE = {
    "local path":r"(?<![\w/])[a-z]:[\\/]|(?:/home/|/users/)[\w.-]+/|\\\\[\w.-]+\\[\w.-]+\\",
    "email":r"[\w.+-]+@[\w.-]+\.[a-z]{2,}",
    "phone":r"(?<!\d)1[3-9]\d{9}(?!\d)",
    "private key":r"-----BEGIN (?:\w+ )?PRIVATE KEY-----",
    "credential":r"\b(?:api[_-]?key|password|access[_-]?token|client[_-]?secret)\s*[:=]\s*['\x22]?[a-z0-9_./+-]{8,}",
    "service token":r"\b(?:gh[pousr]_|sk-(?:proj-)?|github_pat_)[a-z0-9_-]{20,}",
}


def reviewed(root,name):
    path=root
    for segment in name.split("/"):
        if segment in ("",".","..") or "\\" in segment or ":" in segment:
            raise ValueError("Invalid release path")
        path=path/segment
        info=path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Linked release path: "+name)
    if not stat.S_ISREG(info.st_mode) or not path.resolve().is_relative_to(root):
        raise ValueError("Expected a regular file: "+name)
    data=path.read_bytes()
    text=data.decode("utf-8-sig")
    if "\x00" in text or not text.strip():
        raise ValueError("Empty or binary file: "+name)
    for reason,pattern in SENSITIVE.items():
        if re.search(pattern,text,re.I):
            raise ValueError(f"Review {reason} in {name}")
    if name=="LICENSE" and sha256(" ".join(text.split()).encode()).hexdigest()!=LICENSE_DIGEST:
        raise ValueError("Review the complete LICENSE and credit line before building")
    return data


def build(root,destination):
    root=Path(root).resolve(strict=True)
    destination=Path(destination)
    if destination.suffix.lower()!=".zip" or destination.resolve().is_relative_to(root):
        raise ValueError("Choose a new .zip path outside the source directory")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if len({p.casefold() for p in FILES})!=len(FILES) or not {"LICENSE","SKILL.md","README.md"}<=set(FILES):
        raise ValueError("Check release inventory")
    payload={"word-format-skill/"+n:reviewed(root,n) for n in FILES}
    buf=BytesIO()
    with ZipFile(buf,"w") as z:
        for name,data in payload.items():
            info=ZipInfo(name,(1980,1,1,0,0,0))
            info.create_system=3
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)
    with ZipFile(buf) as z:
        if z.namelist()!=list(payload) or any(z.read(k)!=v for k,v in payload.items()):
            raise ValueError("Archive validation failed")
    data=buf.getvalue()
    with destination.open("xb") as handle:
        handle.write(data)
    if destination.read_bytes()!=data:
        raise OSError("On-disk ZIP verification failed")
    return sha256(data).hexdigest()


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination",type=Path,help="New ZIP outside the project")
    args=cli.parse_args()
    print(build(Path(__file__).resolve().parents[1],args.destination))
