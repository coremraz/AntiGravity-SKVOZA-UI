"""Compile shell edits and a renderer delta from the reference releases."""
import base64
import difflib
import gzip
import io
import itertools
import json
import mmap
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import build


def lit(data):
    return {"data": base64.b64encode(data).decode("ascii")}


def edits(before, after):
    left, right = before.splitlines(True), after.splitlines(True)
    pos = list(itertools.accumulate(map(len,left),initial=0))
    ops = []
    for kind,a,b,c,d in difflib.SequenceMatcher(None,left,right).get_opcodes():
        if kind == "equal":
            ops.append({"start":pos[a],"size":pos[b]-pos[a]})
        elif kind != "delete":
            ops.append(lit(b"".join(right[c:d])))
    return ops


def make(stock, platforms):
    raw = (stock/"app.asar").read_bytes()
    assert build.digest(raw)==build.ASAR_HASH
    rules = build.shell_rules(in_place=True)
    modules = {name: (ROOT/name).read_text(encoding="utf-8") for name in ("preview.cjs", "dimensions.cjs")}
    bundle = build.embedded_bundle(stock/"bin/language_server.exe").getvalue()
    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        before = archive.read("main.js")
    after = build.patch_media(build.patch_models(build.patch_attachments(before.decode())))
    after = (build.compile_registry([])+"\n"+after).encode()
    locations = []
    for directory in [stock]+list(platforms):
        if build.file_hash(directory/"app.asar")!=build.ASAR_HASH:
            raise ValueError(f"Unknown shell in {directory}")
        binary = next(p for base in [directory/"bin", directory] for p in base.glob("language_server*") if p.is_file())
        with binary.open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
            start = data.find(bundle)
            if start < 0: raise ValueError(f"Renderer differs in {directory}")
            locations.append(start)
    plan = dict(shellRules=rules,modules=modules,ui=build.digest(before),patchedUI=build.digest(after),
                archive=build.digest(bundle),archiveSize=len(bundle),archivePrefix=base64.b64encode(bundle[:64]).decode("ascii"),offsets=sorted(set(locations)),
                uiOps=edits(before,after))
    assert b"".join(base64.b64decode(op["data"]) if "data" in op else before[op["start"]:op["start"]+op["size"]] for op in plan["uiOps"]) == after
    (ROOT/"installer/plan.json.gz").write_bytes(gzip.compress(json.dumps(plan,separators=(",",":")).encode(),mtime=0))


if __name__ == "__main__":
    make(Path(sys.argv[1]),[Path(p) for p in sys.argv[2:]])
