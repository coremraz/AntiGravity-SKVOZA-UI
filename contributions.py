"""Compile user-selected declarative manifests into the local Hub UI bundle."""
import json
import re
from pathlib import Path


POINTS = {
    "contextMenus": {"open", "reveal", "copyPath", "copyRelative", "quickLook"},
    "dropHandlers": {"reference", "inline"},
    "hoverProviders": {"image", "metadata"},
    "previewProviders": {"image", "video", "audio", "metadata"},
    "subagentBadges": {"text"},
}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}")
ORIGIN = re.compile(r"plugin://[a-z0-9](?:[a-z0-9.-]{0,126}[a-z0-9])?")


def compile_registry(manifests):
    rows = []
    seen = set()
    for path in manifests:
        manifest = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        plugin = manifest.get("id")
        if not isinstance(plugin, str) or not ID.fullmatch(plugin) or plugin in seen:
            raise ValueError(f"{path}: invalid or duplicate plugin id")
        seen.add(plugin)
        origin = manifest.get("origin", "")
        if origin and not ORIGIN.fullmatch(origin):
            raise ValueError(f"{path}: origin must be an exact plugin:// authority")
        ids = set()
        for point, items in manifest["contributes"].items():
            if point not in POINTS or not isinstance(items, list):
                raise ValueError(f"{path}: unknown or malformed contribution {point}")
            for item in items:
                ident, title = item["id"], item["title"]
                match = item.get("match", "*")
                if not ID.fullmatch(ident) or ident in ids or not isinstance(title, str) or not 1 <= len(title) <= 120:
                    raise ValueError(f"{path}: invalid title or duplicate item id {ident}")
                if not isinstance(match, str) or not 1 <= len(match) <= 120 or any(ord(c)<32 for c in match):
                    raise ValueError(f"{path}: invalid filename/model pattern")
                ids.add(ident)
                command = item.get("command")
                action = item.get("action", "text" if point == "subagentBadges" else None)
                if command is not None:
                    if point != "contextMenus" or not origin or not ID.fullmatch(command) or action is not None:
                        raise ValueError(f"{path}: panel commands require a context menu and an exact origin")
                    action = "pluginCommand"
                elif action not in POINTS[point]:
                    raise ValueError(f"{path}: unsupported {point} action {action}")
                rows.append(dict(id=plugin+"."+ident, title=title, match=match, point=point,
                                 action=action, command=command, origin=origin))
    template = Path(__file__).with_name("registry.js").read_text(encoding="utf-8")
    return template.replace("/* manifest rows */ []", json.dumps(rows, ensure_ascii=True), 1)
