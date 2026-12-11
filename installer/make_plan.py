"""Compile copy/literal deltas from verified stock releases. No application binary is distributed."""
import base64
import difflib
import gzip
import io
import itertools
import json
import mmap
import os
from pathlib import Path
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import build


def lit(data):
    return {"data": base64.b64encode(data).decode("ascii")}


def edits(before, after, offset=0):
    left, right = before.splitlines(True), after.splitlines(True)
    pos = list(itertools.accumulate(map(len,left),initial=0))
    ops = []
    for kind,a,b,c,d in difflib.SequenceMatcher(None,left,right).get_opcodes():
        if kind == "equal":
            ops.append({"start":offset+pos[a],"size":pos[b]-pos[a]})
        elif kind != "delete":
            ops.append(lit(b"".join(right[c:d])))
    return ops


def header(data):
    _,h,_,n = struct.unpack_from("<4I",data)
    return 8+h,json.loads(data[16:16+n])["files"]["dist"]["files"]


def shell_delta(raw, patched):
    begin, old = header(raw)
    end, new = header(patched)
    ops = [lit(patched[:end]), {"start":begin,"size":len(raw)-begin}]
    for name,e in sorted(new.items(), key=lambda item:int(item[1].get("offset",0))):
        start = end+int(e.get("offset",0))
        if start < end+len(raw)-begin: continue
        chunk = patched[start:start+e["size"]]
        if name in old:
            orig = begin+int(old[name]["offset"])
            ops += edits(raw[orig:orig+old[name]["size"]],chunk,orig)
        else:
            ops.append(lit(chunk))
    return ops


def make(stock, platforms):
    raw = (stock/"app.asar").read_bytes()
    assert build.digest(raw)==build.ASAR_HASH
    shell = build.patch_shell(raw,in_place=True)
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
    plan = dict(stock=build.ASAR_HASH,shell=build.digest(shell),ui=build.digest(before),patchedUI=build.digest(after),
                archive=build.digest(bundle),archiveSize=len(bundle),offsets=sorted(set(locations)),
                asarOps=shell_delta(raw,shell),uiOps=edits(before,after))
    for src,expected,ops in [(raw,shell,plan["asarOps"]),(before,after,plan["uiOps"])]:
        assert b"".join(base64.b64decode(op["data"]) if "data" in op else src[op["start"]:op["start"]+op["size"]] for op in ops)==expected
    (ROOT/"installer/plan.json.gz").write_bytes(gzip.compress(json.dumps(plan,separators=(",",":")).encode(),mtime=0))


if __name__ == "__main__":
    make(Path(sys.argv[1]),[Path(p) for p in sys.argv[2:]])
