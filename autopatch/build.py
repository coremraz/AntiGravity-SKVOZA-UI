"""Build the Windows host of the shared Rattle policy, with no external crates."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

SRC = Path(__file__).parent / "src"


def compile_host(workers, destination, revision, tests=False):
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        # Rattle's Rust dialect shares its executable syntax with rustc.
        # Remove only the module dialect directive, never translate decisions.
        directive = "#![dialect(Rust)]\n"
        source = (SRC / "lib.rt").read_text(encoding="utf-8")
        assert source.startswith(directive)
        (directory / "policy.rs").write_text(source[len(directive):], encoding="utf-8")
        for file in ("native.rs", "windows.rs", "tests.rs", "task.xml"):
            shutil.copyfile(SRC / file, directory / file)
        (directory / "revision.in").write_text(str(revision))
        hashes = [list(hashlib.sha256(worker).digest()) for worker in workers]
        (directory / "workers.in").write_text(str(hashes))
        cmd = ["rustc", "--edition=2021", "--target=x86_64-pc-windows-msvc", "windows.rs",
               "--remap-path-prefix", work + "=.", "-o", str(Path(destination).resolve())]
        if tests:
            cmd += ["--test"]
        else:
            cmd += ["-Copt-level=z", "-Clto", "-Ccodegen-units=1", "-Cpanic=abort", "-Cstrip=symbols",
                    "-Clink-arg=/Brepro"]
        subprocess.run(cmd, check=True, cwd=directory)
