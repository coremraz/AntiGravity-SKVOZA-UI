// The native composer calls pUb before its inline converters.
const agyDroppedMeta = new Map();
let agyDropWithAlt = false;
window.addEventListener("drop", event => {
  agyDropWithAlt = event.altKey;
  setTimeout(() => { agyDropWithAlt = false; }, 0);
}, true);
const agyChipStyle = document.createElement("style");
agyChipStyle.textContent = '[data-agy-local-file-meta]::after{content:" · " attr(data-agy-local-file-meta);opacity:.72;font-size:.9em}';
document.head?.append(agyChipStyle);

function pUb(file, allowVideo) {
  const local = My(file);
  if (!local) return;
  const mime = file.type.toLowerCase(), name = file.name;
  const choice = globalThis.agyLocalUI?.items("dropHandlers", local)[0]?.action;
  const fileLimit = 20 * 1024 * 1024;
  if (agyDropWithAlt || choice === "reference" || file.size > fileLimit) return local;
  // Use precisely the branches the shipped inline converter can consume.
  if (Cy(name,mime) || Ey(name,mime)) return file.size > 10 * 1024 * 1024 ? local : undefined;
  if (Dy(name,mime)) return file.size > 1024 * 1024 ? local : undefined;
  if (a_a(name,mime)) return local;
  if (["image/png","image/jpeg","image/gif","image/svg+xml","image/webp"].includes(mime) ||
      VZa(name,mime) || (allowVideo && IZa.includes(mime))) return;
  return local;
}

function agyRememberReference(path, file) {
  const uri = BC(path).toString();
  const entry = { meta: {path, name:file.name, size:file.size} };
  agyDroppedMeta.delete(uri);
  if (agyDroppedMeta.size >= 128) agyDroppedMeta.delete(agyDroppedMeta.keys().next().value);
  agyDroppedMeta.set(uri, entry);
  const host = window.electronNative?.fileActions;
  if (host) entry.ready = host.inspect(path,{metadataOnly:true}).then(info => {
    entry.meta = {...entry.meta, ...info};
  }).catch(() => {});
}

function agyDecorateFileChip(element, uri) {
  element.setAttribute("data-file-uri", uri);
  const entry = agyDroppedMeta.get(uri);
  if (!entry) return;
  function display() {
    if (element.getAttribute("data-file-uri") !== uri) return;
    const {size,width,height,duration,path} = entry.meta;
    const parts = [size < 1024 ? size+" B" : size < 1048576 ? Math.round(size/1024)+" KiB" :
      (size/1048576).toFixed(1)+" MiB"];
    if (width && height) parts.push(width+"×"+height);
    if (duration) parts.push(Math.round(duration*10)/10+" s");
    element.dataset.agyLocalFileMeta = parts.join(" · ");
    element.title = path+"\n"+element.dataset.agyLocalFileMeta;
  }
  display();
  entry.ready?.then(display);
}
