import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import unittest
import zipfile

PATCH = Path(__file__).parents[1] / "models.py"
SPEC = importlib.util.spec_from_file_location("models", PATCH)
assert SPEC and SPEC.loader
models = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(models)

SOURCE = '''function tId({conversationId:a,title:b,subtitle:c,loading:d,canceled:f}){F.createElement("span",{"data-testid":"coordinator-card-title",title:z,className:"text-base truncate flex-1 min-w-0"},z)),t&&}
function Erd({conversationId:a,title:b,subtitle:c,canceled:d}){F.createElement("span",{className:C},z),l&&F.createElement(gtd,{neon:v,running:d})}
gde=({panelScope:a,tabId:b})=>{a=bde(a,b);b=a?.title;a=g8b(a?.childCascadeId)?.toolSummary||b||"Subagent";return F.createElement("span",{"data-testid":"subagent-tab-header-title",title:a,className:"min-w-0 truncate font-medium"},a)};'''

SOURCE += 'getCascadeTrajectory:async u=>g(x=>mma( a.isPreview&&"italic")},u),\nr&&!q&&t&&F.createElement'

class ModelPatchTests(unittest.TestCase):
    def _installed_bundle(self):
        override = os.environ.get("AGY_TEST_UI")
        if override:
            return Path(override).read_text(encoding="utf-8")
        server = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "antigravity" / "resources" / "bin" / "language_server.exe"
        if not server.is_file():
            self.skipTest("Set AGY_TEST_UI or install Antigravity 2.40.0")
        patch_root = str(PATCH.parent)
        sys.path.insert(0, patch_root)
        try:
            build_spec = importlib.util.spec_from_file_location("agy_build", PATCH.parent / "build.py")
            assert build_spec and build_spec.loader
            build = importlib.util.module_from_spec(build_spec)
            build_spec.loader.exec_module(build)
        finally:
            sys.path.remove(patch_root)
        archive = build.embedded_bundle(server)
        archive.seek(0)
        with zipfile.ZipFile(archive) as bundle:
            return bundle.read("main.js").decode("utf-8")

    def test_adds_badges_to_coordinator_regular_and_tab_surfaces(self):
        patched = models.transform(SOURCE)
        self.assertIn('F.createElement(agyActualModelBadge,{conversationId:a}))', patched)
        self.assertIn('F.createElement(agyActualModelBadge,{conversationId:a,compact:!0})', patched)
        self.assertIn('F.createElement(agyActualModelBadge,{conversationId:c?.childCascadeId,compact:!0})', patched)
        self.assertNotIn("__agyActualModelStore", patched)
        self.assertNotIn("agy:primary-model", patched)

    def test_rejects_unknown_build_anchors(self):
        with self.assertRaisesRegex(models.ModelPatchError, "model badge runtime insertion"):
            models.transform("const bundle = 'different';")

    def test_node_runtime_card_and_header_data(self):
        result = subprocess.run(["node", str(Path(__file__).with_name("model_runtime.test.js"))], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("model runtime passed", result.stdout)

    def test_installed_bundle_has_all_three_model_surfaces(self):
        import renderer41, renderer42, renderer43
        bundle=self._installed_bundle()
        patch = next((i for i, (mark, _, _) in enumerate(renderer43.PROFILES) if mark in bundle), None)
        if renderer41.MARK in bundle or renderer42.MARK in bundle or patch is not None:
            if patch is not None:
                edits, react = renderer43.model_rules(patch), "I"
            else:
                layout = renderer41 if renderer41.MARK in bundle else renderer42
                edits, react = layout.model_rules(), "H"
            patched=renderer42.transform(bundle, edits)
            self.assertIn("conversationId:a.content.subagentView.childCascadeId,compact:!0",patched)
            self.assertIn(react+".createElement(agyActualModelBadge,{conversationId:a}))",patched)
            self.assertIn(react+".createElement(agyActualModelBadge,{conversationId:a,compact:!0})",patched)
            self.assertIn(react+".createElement(agyActualModelBadge,{conversationId:agyChild,compact:!0})",patched)
            return
        patched = models.transform(bundle)
        self.assertIn('conversationId:a.content.subagentView.childCascadeId,compact:!0', patched)
        self.assertIn('F.createElement(agyActualModelBadge,{conversationId:a}))', patched)
        self.assertIn('F.createElement(agyActualModelBadge,{conversationId:a,compact:!0})', patched)
        self.assertIn('F.createElement(agyActualModelBadge,{conversationId:c?.childCascadeId,compact:!0})', patched)
