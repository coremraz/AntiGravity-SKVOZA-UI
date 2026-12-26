from pathlib import Path
import gzip
import json
import re
import subprocess
import sys
import unittest
sys.path.insert(0,str(Path(__file__).parents[1]))
from media import MARKER, transform
from test_attachments import _ui_source

class MediaPatchTest(unittest.TestCase):
    def test_installer_preview_uri_and_size_boundary(self):
        # Issue #2. Exercise the JS actually shipped in each installer profile,
        # including the short circuit above 20 MiB and the native fallback.
        import build
        plan = Path(__file__).parents[1] / "installer/plan.json.gz"
        profiles = json.loads(gzip.decompress(plan.read_bytes()))["renderers"]
        self.assertEqual([p["marker"] for p in profiles], [r[0] for r in build.RENDERERS])
        for profile in profiles:
            with self.subTest(marker=profile["marker"]):
                rule, = [r for r in profile["rules"] if ".extname(" in r["after"] and "openPreview(" in r["after"]]
                code = rule["after"]
                stat = re.search(r"if\((\w+)&&\w+\.size>d\)return$", code)[1]
                kind, path = re.search(r"([\w$]+)\(([\w$]+)\.extname\(", code).groups()
                script = r"""
const assert = require("node:assert/strict");
const limit = 20 * 1024 * 1024;
async function check(a, stat) {
    let paths = 0, streams = 0;
    const pathApi = {extname(uri) {
        paths++;
        assert.strictEqual(uri, a);
        return require("node:path").posix.extname(uri.path);
    }};
    const classify = ext => ({".jpg":"image", ".mp4":"recording"})[ext] || "text";
    const window = {electronNative:{fileActions:{async openPreview(uri) {
        streams++;
        assert.equal(uri, a.toString());
        return {url:"blob:preview", mime:a.path.endsWith("jpg")?"image/jpeg":"video/mp4"};
    }}}};
    async function read(a, /*STAT*/, d, agyMedia) {
        const /*PATH*/ = pathApi, /*KIND*/ = classify;
        /*HANDLER*/ {type:"oversize"};
        return {type:"native"};
    }
    const result = await read(a, stat, limit, true);
    const large = stat.size > limit;
    assert.equal(paths, large ? 0 : 1);
    assert.equal(streams, large ? 1 : 0);
    assert.equal(result.type, large ? "exists" : "native");
    if (large) {
        assert.equal(result.data.agySize, stat.size);
        assert.equal(result.data.agyMediaKind, a.path.endsWith("jpg")?"image":"recording");
    }
}
(async () => {
    for (const ext of ["jpg","mp4"]) for (const size of [1024, limit, limit+1]) {
        await check({path:"/sample."+ext, toString(){return "file://"+this.path}}, {size,mtime:1});
    }
})().catch(err=>{console.error(err); process.exitCode=1;});
"""
                for key, value in (("STAT", stat), ("PATH", path), ("KIND", kind), ("HANDLER", code)):
                    script = script.replace("/*"+key+"*/", value)
                result = subprocess.run(["node", "-"], input=script, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_exact_components_and_idempotence(self):
        import build
        src=_ui_source(self)
        patched=build.patch_renderer(src)
        self.assertIn(MARKER,patched)
        self.assertEqual(transform(patched),patched)
        self.assertIn('"data-workspace-root":agySubWorkspace',patched)
    def test_unknown_build_is_refused(self):
        with self.assertRaises(ValueError):
            transform("const x=1")
