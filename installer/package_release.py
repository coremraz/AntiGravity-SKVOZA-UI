"""Build six standalone executables and platform archives. Requires the Go toolchain."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import os
from pathlib import Path
import stat
import sys
import subprocess
import tarfile
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from autopatch.build import compile_host
REVISION=11
PRODUCT="AntiGravity-SKVOZA-UI"
OUT=HERE.parent/"dist"
UNIX='''#!/bin/sh
set -eu
base=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
case "$(uname -m)" in
  x86_64|amd64) arch=amd64 ;;
  arm64|aarch64) arch=arm64 ;;
  *) echo "Unsupported CPU: $(uname -m)" >&2; exit 1 ;;
esac
"$base/bin/patch-$arch" ACTION "$@"
'''
WINDOWS=r'''@echo off
setlocal
set "arch=amd64"
if /I "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "arch=arm64"
if /I "%PROCESSOR_ARCHITEW6432%"=="ARM64" set "arch=arm64"
"%~dp0bin\patch-%arch%.exe" ACTION %*
set "code=%errorlevel%"
if "%~1"=="" pause
exit /b %code%
'''
def binary(task):
    osname,arch,dest=task
    exe=dest/(osname+"-"+arch+(".exe" if osname=="windows" else ""))
    subprocess.run(["go","build","-trimpath","-buildvcs=false","-ldflags","-s -w","-o",str(exe),"."],
        cwd=HERE,env={**os.environ,"GOOS":osname,"GOARCH":arch,"CGO_ENABLED":"0"},check=True)
    return osname,arch,exe.read_bytes()


def write_zip(path, items):
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        for name,(data,mode) in items.items():
            entry=zipfile.ZipInfo(name); entry.create_system=3
            entry.external_attr=(stat.S_IFREG|mode)<<16
            z.writestr(entry,data,compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None


def build_archives():
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        dest=Path(temp)
        tasks=[(system,arch,dest) for system in ("windows","darwin","linux") for arch in ("amd64","arm64")]
        with ThreadPoolExecutor(3) as workers:
            bins={(system,arch):b for system,arch,b in workers.map(binary,tasks)}
        assets = []
        for system,label,ext in [("windows","Windows",".cmd"),("darwin","macOS",".command"),("linux","Linux",".sh")]:
            items={}
            for lang in ("ru","en"):
                name=label.lower()+"."+lang+".md"
                items[name]=((HERE.parent/"docs"/name).read_bytes(),0o644)
            for action in ["check","install","uninstall"]:
                script=(WINDOWS if system=="windows" else UNIX).replace("ACTION",action)
                if system=="windows":script=script.replace("\n","\r\n")
                items[action.title()+ext]=(script.encode(),0o755)
            for arch in ("amd64","arm64"):
                items["bin/patch-"+arch+(".exe" if system=="windows" else "")]=(bins[system,arch],0o755)
            if system=="windows":
                host=dest/"AutoPatch.exe"
                compile_host([bins[system,arch] for arch in ("amd64","arm64")],host,REVISION)
                items["AutoPatch.exe"]=(host.read_bytes(),0o755)
                items["Disable AutoPatch.cmd"]=(b'@echo off\r\n"%~dp0AutoPatch.exe" --disable\r\n',0o755)
            prefix=f"{PRODUCT}-r{REVISION}-{label}"
            if system=="linux":
                path=OUT/(prefix+".tar.gz")
                with tarfile.open(path,"w:gz") as t:
                    for name,(data,mode) in items.items():
                        e=tarfile.TarInfo(prefix+"/"+name);e.mode=mode;e.size=len(data)
                        t.addfile(e,io.BytesIO(data))
            else:
                path=OUT/(prefix+".zip")
                write_zip(path,{prefix+"/"+name:item for name,item in items.items()})
            assets.append(path)
        for action in ["Install","Uninstall"]:
            path=OUT/(PRODUCT+"-"+action+"-Windows-x64.exe")
            path.write_bytes(bins["windows","amd64"])
            assets.append(path)
    checks=[hashlib.sha256(p.read_bytes()).hexdigest()+"  "+p.name for p in sorted(assets)]
    (OUT/"SHA256SUMS.txt").write_text("\n".join(checks)+"\n",encoding="utf-8")
    print(OUT)

if __name__=="__main__":
    build_archives()
