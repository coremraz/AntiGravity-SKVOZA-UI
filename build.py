"""Build a separate Windows Antigravity desktop from the installed copy."""

import argparse
import hashlib
import io
import json
import mmap
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import zipfile
import attachments
import media
import models
import renderer41
import renderer42
import renderer43
from contributions import compile_registry

HERE = Path(__file__).resolve().parent
BLOCK = 4 * 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


# These bindings are referenced by injected code outside the edited snippets.
SHELL_DEPENDENCIES = {
    "main.js": ["electron_1 =", "utils_1 =", "languageServer_1 =", "wsl_1 ="],
    "utils.js": ["exports.isLocalHubTopFrame ="],
    "wsl.js": ["exports.getActiveWslDistro ="],
    "languageServer.js": ["exports.getLsBaseUrl =", "path_1.default.join", "if (wsl)"],
    "preload.js": ["electron_1.ipcRenderer.invoke"],
}

UI_DEPENDENCIES = {
    "file references": ["function qy(a){return window.electronNative", "function IC(a){var b=",
                        "function V_a(a,b){a=a.slice", 'var I_a=["video/webm"', "Vf(H.ContextScopeItemSchema"],
    "model badges": ["H.Model[H.Model.UNSPECIFIED]", "function Ud(a,b){if(!a)return{startIndex:",
                     "bI=a=>{var b=(0,F.useContext)($H)", "zj=a=>a;", "var tj={getState:",
                     "var sm=(a,b,...c)=>{var d=b.selector", "Ubb=a=>a.userStatus?.cascadeModelConfigData",
                     "getCascadeTrajectoryGeneratorMetadata(zc(Yfa,", "g8b=a=>rm(b=>",
                     'useContext)(Nz);if(!a)throw Error("useAgentServiceContext'],
    "media viewer": ["var LY=(...a)=>", "var UZ=a=>", "function $o(a){return{role:",
                     "function w0b(a){var b=a.trim()", "function fI(a){a=a.toLowerCase();",
                     "Tg.extname(", "isLocalConversation=", "function iC(a,b)"],
}


def check_dependencies(source, bindings, label):
    for binding in bindings:
        if binding not in source:
            raise ValueError(f"{label} changed: missing {binding!r}")


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Shell anchor missing or ambiguous: {old[:80]}")
    return text.replace(old, new, 1)


def shell_rules(*, in_place):
    rules = {}

    def add(name, *changes):
        rules[name] = [dict(before=before, after=after) for before, after in changes]

    add("languageServer.js", (
        "'--enable_sidecars',",
        "'--enable_sidecars',\n            ...(!wsl ? ['--web_bundle_path', "
        "path_1.default.join(process.resourcesPath, 'local-ui')] : []),"))
    add("customScheme.js", ("protocol.registerSchemesAsPrivileged([",
        "protocol.registerSchemesAsPrivileged([\n        { scheme: 'agy-local-preview', "
        "privileges: { standard: true, secure: true, stream: true } },"))
    main_changes = [(
        "(0, customScheme_1.registerCustomSchemeHandlers)();",
        "(0, customScheme_1.registerCustomSchemeHandlers)();\n    "
        "require('./preview.cjs').registerFileActions(electron_1, {"
        "isLocalHubTopFrame: utils_1.isLocalHubTopFrame, baseUrl: languageServer_1.getLsBaseUrl, "
        "useWsl: wsl_1.getActiveWslDistro });")]
    if not in_place:
        main_changes.append((
            "if (!electron_1.app.isDefaultProtocolClient(PROTOCOL, ...protocolClientArgs)) {\n"
            "    electron_1.app.setAsDefaultProtocolClient(PROTOCOL, ...protocolClientArgs);\n}",
            "// The installed application retains its OS protocol association."))
    add("main.js", *main_changes)
    if not in_place:
        add("updater.js", *[(start, start + suffix) for start, suffix in [
            ("function initAutoUpdater(isHeadless, settingsService) {", "\n    return; // Local copy."),
            ("function checkForUpdates(isManual = false) {", "\n    return; // Update the installed application."),
            ("async function quitAndInstall(isSilent = false) {", "\n    return; // No installer for this copy."),
            ("function applyHostUpdate() {", "\n    return false; // Update the installed application."),
        ]])
    bridge = """if (process.isMainFrame) {
        const fileCall = (action, path, option, root) =>
            electron_1.ipcRenderer.invoke('local-ui:file', action, path, option, root);
        electronNativeAPI.fileActions = {
            inspect: (path, option) => fileCall('inspect', path, option),
            openPreview: async path => {
                const asset = await fileCall('preview', path);
                if (!asset.bytes) return asset;
                const { bytes, mime } = asset;
                return { url: URL.createObjectURL(new Blob([bytes], { type: mime })), mime };
            },
            open: path => navigator.userActivation.isActive
                ? fileCall('open', path) : Promise.reject(Error('Select Open from the file menu')),
            reveal: path => fileCall('reveal', path),
            copyPath: (path, relative, root) => fileCall('copy', path, relative, root),
        };
    }
    """
    expose = "electron_1.contextBridge.exposeInMainWorld('electronNative', electronNativeAPI);"
    add("preload.js", (expose, bridge + expose))
    return rules


def patch_shell(raw, *, in_place=False):
    _, header_size, _, json_size = struct.unpack_from("<4I", raw)
    tree = json.loads(raw[16:16+json_size])
    payload = bytearray(raw[8+header_size:])
    dist = tree["files"]["dist"]["files"]
    manifest = tree["files"]["package.json"]
    start = int(manifest["offset"])
    version = json.loads(payload[start:start+manifest["size"]]).get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("Missing version in Antigravity package.json")
    for name in ("preview.cjs", "dimensions.cjs"):
        if name in dist:
            raise ValueError(f"dist/{name} already exists; check for a previous patch")

    def store(name, data):
        blob = data.encode("utf-8")
        blocks = [digest(blob[i:i+BLOCK]) for i in range(0, len(blob), BLOCK)]
        dist.setdefault(name, {}).update(size=len(blob), offset=str(len(payload)), integrity={
            "algorithm": "SHA256", "hash": digest(blob), "blockSize": BLOCK, "blocks": blocks})
        payload.extend(blob)

    for name, bindings in SHELL_DEPENDENCIES.items():
        entry = dist[name]
        offset = int(entry["offset"])
        check_dependencies(payload[offset:offset+entry["size"]].decode(), bindings, name)

    for name, changes in shell_rules(in_place=in_place).items():
        entry = dist[name]
        offset = int(entry["offset"])
        text = payload[offset:offset+entry["size"]].decode("utf-8")
        for change in changes:
            text = replace_once(text, change["before"], change["after"])
        store(name, text)

    for name in ("preview.cjs", "dimensions.cjs"):
        store(name, (HERE/name).read_text(encoding="utf-8"))
    header = json.dumps(tree, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    padded = (len(header) + 3) & ~3
    return struct.pack("<4I", 4, padded+8, padded+4, len(header)) + header + bytes(padded-len(header)) + payload


def embedded_bundle(file):
    with file.open("rb") as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for match in re.finditer(rb"PK\x05\x06", data):
            end = match.start()
            if end + 22 > len(data):
                continue
            _, _, _, _, _, size, offset, comment = struct.unpack_from("<4s4H2IH", data, end)
            begin = end-size-offset
            if begin < 0 or data[begin:begin+4] != b"PK\x03\x04":
                continue
            candidate = io.BytesIO(data[begin:end+22+comment])
            with zipfile.ZipFile(candidate) as archive:
                if "main.js" in archive.namelist() and "index.html" in archive.namelist():
                    return candidate
    raise ValueError("The matching embedded UI bundle was not found")


def original_rules():
    for component in (attachments, models, media):
        yield from component.rules()


# The Python builder and packaged installer must select the same layout.
# Unknown bundles must not silently fall back to the oldest set of symbols.
RENDERERS = (
    (models.CARD, UI_DEPENDENCIES, original_rules),
    (renderer41.MARK, renderer41.DEPENDENCIES, renderer41.rules),
    (renderer42.MARK, renderer42.DEPENDENCIES, renderer42.rules),
    *renderer43.PROFILES,
)


def patch_renderer(source):
    if media.MARKER in source or "function agyRememberReference(" in source:
        raise ValueError("main.js already contains SKVOZA UI changes")
    matches = [(deps, edits) for marker, deps, edits in RENDERERS if marker in source]
    if len(matches) != 1:
        raise ValueError("main.js: unknown or ambiguous renderer layout")
    deps, edits = matches[0]
    for label, bindings in deps.items():
        check_dependencies(source, bindings, label)
    return renderer42.transform(source, edits()) + media.runtime_suffix()


def patch_web(source, registry, output):
    # The desktop server's directory handler preserves nested icon and language assets.
    with zipfile.ZipFile(source) as original:
        original.extractall(output)
    main = output/"main.js"
    original_js = main.read_bytes().decode("utf-8")
    text = patch_renderer(original_js)
    main.write_bytes((registry + "\n" + text).encode("utf-8"))


def build(install, target, manifests):
    install, target = install.resolve(strict=True), target.resolve()
    if target.exists() or target.is_relative_to(install) or install.is_relative_to(target):
        raise ValueError("Choose a new output directory outside the installation")
    asar = install/"resources"/"app.asar"
    server = install/"resources"/"bin"/"language_server.exe"
    raw = asar.read_bytes()
    shell = patch_shell(raw)
    bundle = embedded_bundle(server)
    registry = compile_registry(manifests)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".agy-build-") as temp:
        stage = Path(temp)/"app"
        shutil.copytree(install, stage, ignore=shutil.ignore_patterns("Uninstall Antigravity.exe"))
        patch_web(bundle, registry, stage/"resources"/"local-ui")
        (stage/"resources"/"app.asar").write_bytes(shell)
        stage.rename(target)
    return target/"Antigravity.exe"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", type=Path, default=Path(os.environ.get("LOCALAPPDATA", "."))/"Programs/antigravity")
    parser.add_argument("--output", type=Path, default=HERE/"Desktop-r13")
    parser.add_argument("--plugin", action="append", default=[], type=Path, help="Local UI contribution manifest")
    args = parser.parse_args()
    try:
        exe = build(args.install, args.output, args.plugin)
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        parser.exit(1, f"Build stopped: {exc}\n")
    print(f"Built: {exe}")


if __name__ == "__main__":
    main()
