"""Windows. Run portable policy tests, optionally a live read-only GitHub check.
--app copies a clean Desktop installation into a temporary directory for a full
patch and rollback. Only --scheduler creates a temporary inert test task.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile

from build import compile_host

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--github", action="store_true")
parser.add_argument("--scheduler", action="store_true", help="register, inspect and remove an inert test task")
parser.add_argument("--app", type=Path)
args = parser.parse_args()
REVISION = 12
archive = ROOT / f"dist/AntiGravity-SKVOZA-UI-r{REVISION}-Windows.zip"

with tempfile.TemporaryDirectory() as work:
    base = Path(work)
    test = base / "test.exe"
    with zipfile.ZipFile(archive) as package:
        workers = [package.read(f"{archive.stem}/bin/patch-{arch}.exe") for arch in ("amd64", "arm64")]
        host = package.read(f"{archive.stem}/AutoPatch.exe")
    compile_host(workers, test, REVISION, tests=True)
    subprocess.run([test], check=True)
    if args.scheduler:
        subprocess.run([test, "--ignored", "temporary_schedule", "--nocapture"], check=True)
    if args.github:
        subprocess.run([test, "--ignored", "live_github", "--nocapture"], check=True)
    if args.app:
        home = base / "AntiGravity-SKVOZA-UI/Auto"
        home.mkdir(parents=True)
        client = base / "Test Desktop"
        helper = home / "patch.exe"
        helper.write_bytes(workers[0])
        exe = home / "AutoPatch.exe"
        exe.write_bytes(host)
        env = dict(os.environ, LOCALAPPDATA=str(base), SKVOZA_TEST_HOME=str(base))
        env.pop("SKVOZA_WAIT_EXIT", None)
        (home / "target.txt").write_text(str(client), encoding="utf-8")
        (home / "state.txt").write_text(f"0 0 0 0 {int(time.time())+800} {REVISION}")
        (home / "revision.txt").write_text(str(REVISION))

        def tick(result):
            # Simulate the next application deadline without sleeping a minute.
            state = home / "state.txt"
            state.write_text(" ".join(state.read_text().split()[:6] + ["0"]))
            subprocess.run([test, "--ignored", "isolated_tick"], check=True, timeout=180,
                           env=dict(env, SKVOZA_EXPECT=result))

        tick("idle")
        shutil.copytree(args.app.resolve(strict=True), client)
        asar = client / "resources/app.asar"
        ui = client / "resources/local-ui/main.js"
        before = asar.read_bytes()
        assert not ui.exists(), "Use a clean app directory"
        tick("installed")
        assert b"agyRememberReference" in ui.read_bytes()
        tick("idle")
        start = time.perf_counter()
        for _ in range(10):
            subprocess.run([exe, "--tick"], env=env, check=True, timeout=10)
        print(f"Mean idle tick including startup: {(time.perf_counter()-start)*100:.1f} ms")
        subprocess.run([helper, "uninstall", "--app", client], env=env, check=True)
        assert not ui.exists() and asar.read_bytes() == before and (home / "paused").exists()
        tick("idle")
        (home / "paused").unlink()
        # A harmless process bearing the client's name exercises real process
        # handles without launching Desktop or touching the user's profile.
        program = client / "Antigravity.exe"
        shutil.copyfile(Path(os.environ["SystemRoot"]) / "System32/cmd.exe", program)
        with subprocess.Popen([program, "/d", "/q"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                              env=env, creationflags=subprocess.CREATE_NO_WINDOW) as busy:
            tick("waiting")
            assert not ui.exists()
            with subprocess.Popen([test, "--ignored", "isolated_tick"],
                                  env=dict(env, SKVOZA_WAIT_EXIT="1", SKVOZA_EXPECT="installed")) as waiter:
                try:
                    for _ in range(100):
                        if (home / "wait.lock").exists():
                            break
                        time.sleep(.02)
                    assert (home / "wait.lock").exists() and waiter.poll() is None
                    time.sleep(.15)
                    assert not ui.exists() and busy.poll() is None
                    start = time.perf_counter()
                    busy.stdin.close()
                    busy.wait(timeout=5)
                    assert waiter.wait(timeout=180) == 0
                    print(f"Exit to patch: {time.perf_counter()-start:.2f} s")
                finally:
                    if waiter.poll() is None:
                        waiter.terminate()
        assert ui.exists()
        subprocess.run([helper, "uninstall", "--app", client], env=env, check=True)
        assert not ui.exists() and asar.read_bytes() == before
        (home / "paused").unlink()
        (client / "resources/bin/language_server.exe").write_bytes(b"unknown build")
        tick("incompatible")
        tick("idle")
        assert not ui.exists() and asar.read_bytes() == before
        print("Rollback, pause and compatibility checks passed")
