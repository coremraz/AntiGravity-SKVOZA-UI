"""Compile the same targeted JavaScript edits used by the Python builder."""
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import media


def make():
    renderers = []
    for marker, deps, rules in build.RENDERERS:
        edits = [dict(before=a, after=b, label=label, count=n) for a, b, label, n in rules()]
        if not any(r["before"] == marker and r["count"] == 1 for r in edits):
            raise ValueError(f"Renderer marker must be a unique edit: {marker}")
        renderers.append(dict(marker=marker, dependencies=deps, rules=edits))
    plan = dict(
        shellRules=build.shell_rules(in_place=True),
        shellDependencies=build.SHELL_DEPENDENCIES,
        modules={name: (ROOT / name).read_text(encoding="utf-8")
                 for name in ("preview.cjs", "dimensions.cjs")},
        renderers=renderers,
        prefix=build.compile_registry([]) + "\n",
        suffix=media.runtime_suffix(),
    )
    data = json.dumps(plan, separators=(",", ":")).encode()
    (ROOT / "installer/plan.json.gz").write_bytes(gzip.compress(data, mtime=0))


if __name__ == "__main__":
    make()
