from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).parents[1]))
from media import MARKER, transform
from test_attachments import _ui_source

class MediaPatchTest(unittest.TestCase):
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
