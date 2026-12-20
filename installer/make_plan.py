"""Compile the same targeted JavaScript edits used by the Python builder."""
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import attachments
import build
import media
import models
import renderer42


def make():
    edits = []
    for component in (attachments, models, media):
        for before, after, label, count in component.rules():
            edits.append(dict(before=before, after=after, label=label, count=count))
    plan = dict(
        shellRules=build.shell_rules(in_place=True),
        shellDependencies=build.SHELL_DEPENDENCIES,
        modules={name: (ROOT / name).read_text(encoding="utf-8")
                 for name in ("preview.cjs", "dimensions.cjs")},
        uiDependencies=build.UI_DEPENDENCIES,
        uiRules=edits,
        alternate=dict(marker=renderer42.MARK, uiDependencies=renderer42.DEPENDENCIES,
                       uiRules=[dict(before=a, after=b, label=label, count=n)
                                for a, b, label, n in renderer42.rules()]),
        prefix=build.compile_registry([]) + "\n",
        suffix=media.runtime_suffix(),
    )
    data = json.dumps(plan, separators=(",", ":")).encode()
    (ROOT / "installer/plan.json.gz").write_bytes(gzip.compress(data, mtime=0))


if __name__ == "__main__":
    make()
