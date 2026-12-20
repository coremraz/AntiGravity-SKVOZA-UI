"""Build the native Windows host with pinned Win32 bindings."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).parent.resolve()


def compile_host(workers, destination, revision, tests=False):
    hashes = [list(hashlib.sha256(worker).digest()) for worker in workers]
    command = ["cargo", "test" if tests else "build", "--locked",
               "--target=x86_64-pc-windows-msvc", "--message-format=json"]
    command += ["--no-run"] if tests else ["--release"]
    env = dict(os.environ, SKVOZA_WORKERS=json.dumps(hashes), SKVOZA_REV=str(revision),
               CARGO_TARGET_DIR=str(HERE.parent/"dist"/"cargo"))
    output = subprocess.run(command, cwd=HERE, stdout=subprocess.PIPE, env=env)
    binary = None
    for line in output.stdout.splitlines():
        message = json.loads(line)
        if message.get("reason") == "compiler-message":
            print(message["message"]["rendered"])
        if message.get("executable"):
            binary = message["executable"]
    output.check_returncode()
    if not binary:
        raise RuntimeError("Cargo produced no executable")
    shutil.copyfile(binary, destination)
