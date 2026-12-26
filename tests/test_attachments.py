from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
import unittest


PATCH = Path(__file__).parents[1] / "attachments.py"
SPEC = importlib.util.spec_from_file_location("attachments", PATCH)
assert SPEC and SPEC.loader
attachments = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(attachments)


def _ui_source(test: unittest.TestCase) -> str:
    override = os.environ.get("AGY_TEST_UI")
    if override:
        return Path(override).read_text(encoding="utf-8")

    server = (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "Programs"
        / "antigravity"
        / "resources"
        / "bin"
        / "language_server.exe"
    )
    if not server.is_file():
        test.skipTest("Set AGY_TEST_UI or install Antigravity 2.40.0 for bundle syntax checking")

    patch_root = str(PATCH.parents[0])
    sys.path.insert(0, patch_root)
    try:
        build_spec = importlib.util.spec_from_file_location("agy_build", PATCH.parents[0] / "build.py")
        assert build_spec and build_spec.loader
        build = importlib.util.module_from_spec(build_spec)
        build_spec.loader.exec_module(build)
    finally:
        sys.path.remove(patch_root)
    archive_bytes = build.embedded_bundle(server)
    archive_bytes.seek(0)
    with zipfile.ZipFile(archive_bytes) as archive:
        return archive.read("main.js").decode("utf-8")


class AttachmentPatchTests(unittest.TestCase):
    def test_actual_bundle_is_syntactically_valid_after_transform(self) -> None:
        bundle = _ui_source(self)
        import build
        patched = build.patch_renderer(bundle)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".js", encoding="utf-8", delete=False
        ) as output:
            output.write(patched)
            output_path = Path(output.name)
        try:
            checked = subprocess.run(
                ["node", "--check", str(output_path)], capture_output=True, text=True
            )
        finally:
            output_path.unlink(missing_ok=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_selector_creates_path_mentions_without_file_reads_or_uploads(self) -> None:
        bundle = _ui_source(self)
        import renderer41, renderer42, renderer43
        patch = next((i for i, (mark, _, _) in enumerate(renderer43.PROFILES) if mark in bundle), None)
        if renderer41.MARK in bundle:
            codecs = bundle[bundle.index("var c2a="):bundle.index("function N2a(a,b=")]
            native_mention = bundle[bundle.index("function e7a(a,b)"):bundle.index("var f7a=a=>")]
            start = bundle.index("Ef=(0,H.useCallback)(Xc=>") + len("Ef=(0,H.useCallback)(")
            handle_paths = bundle[start:bundle.index(",[Qh,im,vc])",start)]
            runtime, drop, _ = [after for _,after,*rest in renderer41.attachment_rules()]
        elif renderer42.MARK in bundle:
            codecs = bundle[bundle.index("var J2a="):bundle.index("function t3a(a,b=")]
            native_mention = bundle[bundle.index("function O7a(a,b)"):bundle.index("var P7a=a=>")]
            start = bundle.index("rf=(0,H.useCallback)(Tc=>") + len("rf=(0,H.useCallback)(")
            handle_paths = bundle[start:bundle.index(",[bd,df,xc])",start)]
            runtime, drop, _ = [after for _,after,*rest in renderer42.attachment_rules()]
        elif patch is not None:
            files = renderer43.bindings(patch)[0]
            codecs = bundle[bundle.index("var "+files["J2a"]+"="):bundle.index(("function g5a(a,b=", "function j5a(a,b=")[patch])]
            native_mention = bundle[bundle.index(("function D9a(a,b)", "function G9a(a,b)")[patch]):bundle.index(("var E9a=a=>", "var H9a=a=>")[patch])]
            prefix = "nh=(0,I.useCallback)("
            start = bundle.index(prefix + ("Yc=>", "Xc=>")[patch]) + len(prefix)
            handle_paths = bundle[start:bundle.index(",[lf,Rf,bd])", start)]
            runtime, drop, _ = [after for _,after,*rest in renderer43.attachment_rules(patch)]
        else:
            runtime,drop=attachments._PATH_SELECTOR,attachments._ROUTED_DROP
            codecs = bundle[bundle.index("var I_a="):bundle.index("function c0a(a,b=")]
            native_mention = bundle[bundle.index("function B4a(a,b)"):bundle.index("var C4a=a=>")]
            start = bundle.index("Jr=(0,F.useCallback)(Qc=>") + len("Jr=(0,F.useCallback)(")
            handle_paths = bundle[start:bundle.index(",[jj,xi,Ea])",start)]
        harness = Path(__file__).with_name("attachments.test.cjs").read_text(encoding="utf-8")
        if renderer41.MARK in bundle:
            harness = renderer42.rename(harness,dict(qy="Cx",IC="qC",zc="Ac",H="I",Yy="ky",ac="yb",xQb="dVb",jj="Qh",BYb="ZZb",q="r"))
        elif renderer42.MARK in bundle:
            harness = renderer42.rename(harness,dict(qy="jy",IC="bD",zc="Ec",H="J",Yy="Uy",ac="Ib",xQb="GXb",jj="bd",BYb="n2b",q="r"))
        elif patch is not None:
            harness = renderer42.rename(harness, dict(qy=files["jy"], IC=files["bD"], H="J", ac="Ab",
                zc=("Cc","Bc")[patch], Yy=("qz","pz")[patch], xQb=("r_b","u_b")[patch],
                jj="lf", BYb=files["n2b"], q="r"))
        for name, value in [("CODECS",codecs),("MENTION",native_mention),("HANDLE",handle_paths),
                            ("RUNTIME",runtime),("DROP",drop)]:
            harness = harness.replace("/*"+name+"*/",value)
        result = subprocess.run(["node","-"],input=harness,capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(result.returncode,0,result.stderr)

    def test_transform_rejects_missing_selector(self) -> None:
        with self.assertRaisesRegex(attachments.AttachmentPatchError, "local path mention selector"):
            attachments.transform("not the shipped bundle")
