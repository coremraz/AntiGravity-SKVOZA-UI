/* Trusted Antigravity renderer UI for local-file links and IconPill chips. */
(() => {
  "use strict";
  if (window.__agyFileUi || window !== window.top || !window.electronNative?.fileActions) return;
  window.__agyFileUi = true;

  const api = () => window.electronNative?.fileActions;
  const image = /\.(avif|bmp|gif|heic|jpe?g|png|svg|tiff?|webp)$/i;
  const video = /\.(avi|m4v|mkv|mov|mp4|mpeg|mpg|webm)$/i;
  const audio = /\.(aac|flac|m4a|mp3|ogg|opus|wav|weba)$/i;
  const state = { active: null, opener: null, nativeOpenTarget: null, generation: 0, hoverGeneration: 0, hoverTimer: null, zoom: 1, pan: { x: 0, y: 0 }, drag: null };

  const style = document.createElement("style");
  const surface = "agy-overlay bg-card text-foreground border border-border rounded-[10px] shadow-md";
  const menuItem = "agy-overlay-item w-full px-2 py-1 text-left text-compact pointer-coarse:min-h-10 pointer-coarse:py-2 pointer-coarse:text-base cursor-pointer data-[disabled]:cursor-not-allowed data-[disabled]:opacity-50 outline-none no-focus-ring transition-colors select-none flex items-center gap-1.5 rounded-md focus:bg-secondary focus:text-foreground";
  const subagentSelector = '[data-testid="subagent-tab-conversation"]';
  style.textContent = `
    .agy-file-popover,.agy-file-menu{position:fixed;z-index:2147483646;max-width:360px}
    .agy-file-popover{padding:8px;pointer-events:none}
    .agy-file-popover strong{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .agy-file-popover small{color:var(--muted-foreground)}
    .agy-file-popover img{display:block;margin-top:6px;max-width:280px;max-height:160px;object-fit:contain}
    .agy-file-overlay{position:fixed;inset:0;z-index:2147483647;background:rgb(0 0 0 / 65%);display:grid;place-items:center;padding:32px}
    .agy-file-overlay[hidden]{display:none}
    .agy-file-dialog{position:relative;display:grid;grid-template-rows:auto minmax(0,1fr);width:min(1200px,100%);height:min(88vh,900px);overflow:hidden}
    .agy-file-toolbar{display:flex;gap:8px;align-items:center;padding:8px 10px}
    .agy-file-toolbar span{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .agy-file-toolbar button,.agy-file-nav{border:0;border-radius:6px;background:var(--secondary);color:var(--foreground);padding:5px 8px;cursor:pointer}
    .agy-file-stage{min-height:0;display:grid;grid-template:minmax(0,1fr) / minmax(0,1fr);place-items:center;overflow:hidden}
    .agy-file-stage img{max-width:100%;max-height:100%;object-fit:contain;touch-action:none;user-select:none;-webkit-user-drag:none;cursor:grab;transform-origin:center}
    .agy-file-stage[data-panning],.agy-file-stage[data-panning] img{cursor:grabbing}
    .agy-file-stage video,.agy-file-stage audio{max-width:94%;max-height:94%}
    .agy-file-nav{position:absolute;top:50%;border-radius:50%;width:38px;height:38px}
    .agy-file-prev{left:12px}.agy-file-next{right:12px}
    [data-testid="media-viewport-stage"] img{-webkit-user-drag:none}
  `;
  document.head.append(style);

  function localPath(element) {
    for (let current = element; current && current !== document.documentElement; current = current.parentElement) {
      const explicit = current.dataset?.filePath || current.dataset?.fileUri || current.dataset?.uri || current.dataset?.path;
      if (explicit?.startsWith("/") && !explicit.startsWith("//")) return explicit;
      for (const value of [current.dataset?.filePath, current.dataset?.fileUri, current.dataset?.uri,
        current.getAttribute?.("data-path"), current.getAttribute?.("href"),
        current.matches?.("img,video,audio") ? current.getAttribute("src") : null]) {
        if (!value) continue;
        if (/^file:/i.test(value)) {
          try {
            const url = new URL(value);
            if (!url.hostname || url.hostname === "localhost") return decodeURIComponent(url.pathname).replace(/^\/([A-Za-z]:)/, "$1");
          } catch { /* malformed URI */ }
          continue;
        }
        if (/^(?:[A-Za-z]:[\\/]|\\\\)/.test(value)) return value;
      }
    }
    return null;
  }
  function mediaPath(path) { return image.test(path) || video.test(path) || audio.test(path); }
  const fileSelector = '[data-file-uri],[data-file-path],[data-uri],a[href],img[src^="file:"],video[src^="file:"],audio[src^="file:"]';
  function localItems(root) {
    const seen = new Set();
    return [...root.querySelectorAll(fileSelector)].filter(element => {
      const path = localPath(element);
      if (!path || seen.has(path) || element.closest(subagentSelector)!==root) return false;
      seen.add(path);
      return true;
    });
  }
  function scopeOf(element) { return element.closest("[data-quotable-pane-cascade-id],[data-subagent-id],[data-cascade-id]") || document.body; }
  function workspaceRoot(element) {
    const pane = element?.closest("[data-workspace-root]");
    if (pane) return pane.dataset.workspaceRoot || null;
    if (scopeOf(element)!==document.body) return null;
    const visible = [...document.querySelectorAll("[data-workspace-root]")].filter(el=>el.getClientRects().length);
    const roots = new Set(visible.map(el=>el.dataset.workspaceRoot).filter(Boolean));
    return roots.size===1 ? [...roots][0] : null;
  }
  function formatSize(value) { if (!Number.isFinite(value)) return ""; const units = ["B", "KB", "MB", "GB", "TB"]; let size = value, index = 0; while (size >= 1024 && index < units.length - 1) { size /= 1024; index += 1; } return `${size.toFixed(index ? 1 : 0)} ${units[index]}`; }
  function metadata(info) { return [formatSize(info?.size), info?.width && info?.height ? `${info.width}×${info.height}` : "", info?.duration ? `${Math.floor(info.duration / 60)}:${String(Math.round(info.duration % 60)).padStart(2, "0")}` : ""].filter(Boolean).join(" · "); }
  async function inspect(path, option) { try { return await api()?.inspect?.(path, option) || { path, name: path.split(/[\\/]/).pop() }; } catch { return { path, name: path.split(/[\\/]/).pop(), kind: "other" }; } }
  async function preview(path) { try { const result = await (api()?.preview?.(path) || api()?.openPreview?.(path)); return typeof result === "string" ? { url: result } : result || {}; } catch { return {}; } }
  function removeTransient() { document.querySelectorAll(".agy-file-popover,.agy-file-menu").forEach(element => element.remove()); }
  function showError(error) {
    const notice = document.createElement("div");
    notice.className = "agy-file-popover " + surface;
    notice.setAttribute("role", "alert");
    notice.textContent = error instanceof Error ? error.message : String(error);
    place(notice, innerWidth / 2 - 150, 18);
    setTimeout(() => notice.remove(), 4500);
  }
  function place(element, x, y) { document.body.append(element); const rect = element.getBoundingClientRect(); element.style.left = `${Math.min(x, innerWidth - rect.width - 8)}px`; element.style.top = `${Math.min(y, innerHeight - rect.height - 8)}px`; }

  const overlay = document.createElement("div");
  overlay.className = "agy-file-overlay";
  overlay.hidden = true;
  overlay.innerHTML = '<section class="agy-file-dialog" role="dialog" aria-modal="true"><header class="agy-file-toolbar"><span></span><button data-action="copy">Copy path</button><button data-action="reveal">Explorer</button><button data-action="tab">Open tab</button><button data-action="close">Close</button></header><main class="agy-file-stage"></main><button class="agy-file-nav agy-file-prev">←</button><button class="agy-file-nav agy-file-next">→</button></section>';
  document.body.append(overlay);
  overlay.querySelector(".agy-file-dialog").className += " " + surface;
  function releasePreview(url) {
    if (url?.startsWith("blob:")) URL.revokeObjectURL(url);
  }
  function stage() {
    const element = overlay.querySelector(".agy-file-stage");
    releasePreview(element.querySelector("img")?.src);
    element.replaceChildren();
    return element;
  }
  function applyTransform() { const picture = overlay.querySelector("img"); if (picture) picture.style.transform = `translate(${state.pan.x}px,${state.pan.y}px) scale(${state.zoom})`; }
  function close() { const origin=state.returnFocus; stopPan(); state.generation++; state.active=null; state.opener=null; overlay.hidden=true; stage(); if(origin?.isConnected)origin.focus({preventScroll:true}); }
  function gallery(delta) {
    if (!state.opener) return;
    const root = state.opener.closest(subagentSelector);
    if (!root) return;
    const items = localItems(root);
    const paths = items.map(localPath);
    const index = paths.indexOf(state.active);
    if (!paths.length) return;
    const next = (index + delta + paths.length) % paths.length;
    state.opener = items[next];
    void render(paths[next]);
  }
  async function render(path) {
    stopPan(); stage();
    const generation = ++state.generation; state.active = path; state.zoom = 1; state.pan = { x: 0, y: 0 };
    // Don't wait for the OS thumbnailer on every gallery navigation.
    const info = await inspect(path, { metadataOnly: true });
    if (generation !== state.generation || overlay.hidden) return;
    const viewer = stage();
    const kind = info.kind || (image.test(path) ? "image" : video.test(path) ? "video" : audio.test(path) ? "audio" : "other");
    const providers = pluginItems("previewProviders", path).map(item => item.action);
    overlay.querySelector(".agy-file-toolbar span").textContent = `${info.name || path.split(/[\\/]/).pop()}${metadata(info) ? ` · ${metadata(info)}` : ""}`;
    if (providers.includes("metadata")) {
      viewer.textContent = metadata(info) || "Metadata preview";
      return;
    }
    if (providers.length && !providers.includes(kind) && !providers.includes("metadata")) {
      viewer.textContent = "This preview provider only supports a different media type";
      return;
    }
    const asset = await preview(path);
    if (generation !== state.generation || overlay.hidden) {
      releasePreview(asset.url);
      return;
    }
    const url = asset.url || asset.previewUrl;
    if (kind === "image") {
      const node = new Image();
      node.draggable = false;
      node.alt = info.name || "Preview";
      const failed = () => {
        if (generation !== state.generation || node.parentElement !== viewer) return;
        releasePreview(node.src);
        viewer.textContent = "Could not load this image. Try Open tab.";
      };
      const fallback = async () => {
        if (generation !== state.generation || node.parentElement !== viewer) return;
        const thumb = info.previewUrl || (await inspect(path)).previewUrl;
        if (generation !== state.generation || node.parentElement !== viewer) return;
        if (!thumb || thumb === url) return failed();
        releasePreview(node.src);
        node.onerror = failed;
        node.src = thumb;
      };
      viewer.append(node);
      node.onerror = fallback;
      if (url) node.src = url;
      else void fallback();
      return;
    }
    if (url && kind === "video") { const node = document.createElement("video"); node.src = url; node.controls = true; node.autoplay = true; viewer.append(node); return; }
    if (url && kind === "audio") { const node = document.createElement("audio"); node.src = url; node.controls = true; node.autoplay = true; viewer.append(node); return; }
    viewer.textContent = "QuickLook is unavailable for this file";
  }
  async function open(path, opener) {
    clearTimeout(state.hoverTimer); state.hoverGeneration++; removeTransient();
    if (!opener?.isConnected) return;
    if (!opener.closest(subagentSelector)) { opener.click(); return; }
    state.returnFocus = state.opener = opener;
    overlay.hidden = false; overlay.querySelector('[data-action="close"]').focus({preventScroll:true});
    await render(path);
  }
  function openInTab() {
    // Reuse the original chip. The renderer's existing Ctrl/Command-click
    // handling owns the native Antigravity tab, so this never creates a
    // browser window or an externally navigated page.
    const target = state.opener;
    if (!target?.isConnected) return;
    close();
    state.nativeOpenTarget = target;
    target.focus({ preventScroll: true });
    try { target.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true, ctrlKey: true, metaKey: navigator.platform.includes("Mac") })); }
    finally { state.nativeOpenTarget = null; }
  }
  function pluginItems(point, path) { try { return globalThis.agyLocalUI?.items?.(point, path) || []; } catch { return []; } }
  function execute(action, path, root, opener) { if (action === "quickLook") return open(path, opener); if (action === "open") return api()?.open?.(path); if (action === "reveal") return api()?.reveal?.(path); if (action === "copyPath") return api()?.copyPath?.(path, false); if (action === "copyRelative") return api()?.copyPath?.(path, true, root); }
  const iconStrokes = {
    open: "M9 3h4v4 M13 3 7 9 M7 4H4a1 1 0 0 0-1 1v7a1 1 0 0 0 1 1h7a1 1 0 0 0 1-1V9",
    reveal: "M2 5V4a1 1 0 0 1 1-1h3l1.5 2H13a1 1 0 0 1 1 1v1 M2 6.5h11.5l-1.6 6H2z",
    copyPath: "M6.5 5.5h6v7.5h-6z M9.5 3h-6v7",
    copyRelative: "M3 3v6a2 2 0 0 0 2 2h2 M5.5 9 7.5 11l-2 2 M9 3h4v6H9z",
    panel: "M2 3.5h12v9H2z M9.5 3.5v9",
    quickLook: "M1.5 8S4 3.8 8 3.8 14.5 8 14.5 8 12 12.2 8 12.2 1.5 8 1.5 8z M9.6 8a1.6 1.6 0 1 1-3.2 0 1.6 1.6 0 1 1 3.2 0",
    plugin: "M6 3.5 3 8l3 4.5 M10 3.5 13 8l-3 4.5"
  };
  function menuIcon(action) {
    const ns = "http://www.w3.org/2000/svg";
    const icon = document.createElementNS(ns,"svg"), line = document.createElementNS(ns,"path");
    for (const [key,value] of Object.entries({viewBox:"0 0 16 16",width:"16",height:"16",fill:"none",stroke:"currentColor","stroke-width":"1.4","stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true",focusable:"false"})) icon.setAttribute(key,value);
    icon.style.flex = "0 0 16px";
    line.setAttribute("d",iconStrokes[action] || iconStrokes.plugin);
    icon.append(line);
    return icon;
  }
  function showMenu(path, x, y, opener) {
    clearTimeout(state.hoverTimer); state.hoverGeneration++; removeTransient();
    const menu = document.createElement("div");
    menu.className = "agy-file-menu " + surface + " outline-none no-focus-ring min-w-[160px] p-1 flex flex-col gap-px scrollbar-none";
    menu.setAttribute("role","menu");
    const root = workspaceRoot(opener);
    const quick = Boolean(opener.closest(subagentSelector));
    const manager = /mac/i.test(navigator.platform) ? "Finder" : /win/i.test(navigator.platform) ? "Explorer" : "file manager";
    const actions = [["open","Open in default app", () => api()?.open?.(path)], ["reveal","Show in "+manager, () => api()?.reveal?.(path)], ["copyPath","Copy path", () => api()?.copyPath?.(path, false)], ["copyRelative","Copy relative path", () => api()?.copyPath?.(path, true, root), !root], [quick?"quickLook":"panel",quick?"QuickLook":"Open in side panel", () => open(path, opener)]];
    for (const item of pluginItems("contextMenus", path)) actions.push([item.action,item.title, () => item.action === "pluginCommand" ? globalThis.agyLocalUI.invoke(item, path) : execute(item.action, path, root, opener)]);
    for (const [action,title, callback, disabled] of actions) {
      const button = document.createElement("button");
      button.type = "button"; button.setAttribute("role","menuitem");
      button.className = menuItem + (disabled ? "" : " hover:bg-secondary");
      button.append(menuIcon(action),document.createTextNode(title)); button.disabled = !!disabled;
      if (disabled) { button.title = "No workspace is associated with this file"; button.dataset.disabled = ""; }
      button.onclick = () => { removeTransient(); Promise.resolve(callback()).catch(showError); };
      menu.append(button);
    }
    place(menu, x, y);
  }
  async function showHover(path, x, y, generation) {
    // inspect() returns the host's bounded thumbnail. Hover must never ask for
    // the full image or create a streaming grant.
    const info = await inspect(path);
    if (generation !== state.hoverGeneration) return;
    const card = document.createElement("div"); card.className = "agy-file-popover " + surface;
    const title = document.createElement("strong"); title.textContent = info.name || path.split(/[\\/]/).pop(); const details = document.createElement("small"); details.textContent = metadata(info) || path; card.append(title, details);
    const providers = pluginItems("hoverProviders", path);
    if (!providers.some(item => item.action === "metadata") && (info.kind === "image" || image.test(path)) && info.previewUrl) { const thumbnail = new Image(); thumbnail.src = info.previewUrl; thumbnail.alt = ""; card.append(thumbnail); }
    for (const item of providers) { const row = document.createElement("small"); row.textContent = item.title; card.append(row); }
    place(card, x + 12, y + 12);
  }

  overlay.addEventListener("click", event => { if (event.target === overlay) close(); const action = event.target.dataset.action; if (action === "close") close(); if (action === "copy") void api()?.copyPath?.(state.active, false); if (action === "reveal") void api()?.reveal?.(state.active); if (action === "tab") openInTab(); if (event.target.closest(".agy-file-prev")) gallery(-1); if (event.target.closest(".agy-file-next")) gallery(1); });
  overlay.addEventListener("wheel", event => { if (!overlay.hidden && overlay.querySelector("img")) { event.preventDefault(); state.zoom = Math.max(.25, Math.min(6, state.zoom * (event.deltaY < 0 ? 1.12 : .88))); applyTransform(); } }, { passive: false });
  const viewer = overlay.querySelector(".agy-file-stage");
  function stopPan(event) {
    const drag = state.drag;
    if (!drag || (event?.pointerId != null && event.pointerId !== drag.id)) return;
    state.drag = null;
    delete viewer.dataset.panning;
    if (viewer.hasPointerCapture(drag.id)) viewer.releasePointerCapture(drag.id);
  }
  viewer.addEventListener("dragstart", event => { if (event.target.matches("img")) event.preventDefault(); });
  viewer.addEventListener("pointerdown", event => {
    if (!event.isPrimary || event.button !== 0 || !event.target.matches("img")) return;
    event.preventDefault();
    viewer.setPointerCapture(event.pointerId);
    state.drag = { id: event.pointerId, x: event.clientX - state.pan.x, y: event.clientY - state.pan.y };
    viewer.dataset.panning = "";
  });
  viewer.addEventListener("pointermove", event => {
    if (state.drag?.id !== event.pointerId) return;
    if (!(event.buttons & 1)) { stopPan(event); return; }
    state.pan = { x: event.clientX - state.drag.x, y: event.clientY - state.drag.y };
    applyTransform();
  });
  for (const type of ["pointerup","pointercancel","lostpointercapture"]) viewer.addEventListener(type, stopPan);
  window.addEventListener("blur", stopPan);
  document.addEventListener("keydown", event => {
    if (overlay.hidden) {
      if (event.key === "Escape") removeTransient();
      return;
    }
    if (!["Escape"," ","ArrowLeft","ArrowRight","Tab"].includes(event.key)) return;
    event.stopImmediatePropagation();
    if (event.key === "Tab") {
      const buttons = [...overlay.querySelectorAll("button:not(:disabled), video[controls], audio[controls]")];
      const i = buttons.indexOf(document.activeElement);
      if ((!event.shiftKey && i===buttons.length-1) || (event.shiftKey && i<=0)) {
        event.preventDefault(); buttons[event.shiftKey ? buttons.length-1 : 0]?.focus();
      }
      return;
    }
    if (event.key === " " && !overlay.querySelector("img")) {
      if (!event.target.closest("video,audio")) event.preventDefault();
      return;
    }
    event.preventDefault();
    if (event.key === "Escape" || event.key === " ") close();
    else gallery(event.key === "ArrowLeft" ? -1 : 1);
  },true);
  document.addEventListener("contextmenu", event => { const path = localPath(event.target); if (!path) return; event.preventDefault(); event.stopImmediatePropagation(); showMenu(path, event.clientX, event.clientY, event.target.closest(fileSelector) || event.target); }, true);
  document.addEventListener("click", event => {
    if (!event.target.closest?.(subagentSelector) || event.ctrlKey || event.metaKey || event.button !== 0) return;
    const path = localPath(event.target), origin = event.target.closest(fileSelector);
    if (!origin || !path || origin === state.nativeOpenTarget || !mediaPath(path)) return;
    const control = event.target.closest("button,input,select,textarea,[role=button]");
    if (origin.dataset.testid === "artifact-card" && control && control !== origin && origin.contains(control)) return;
    event.preventDefault(); event.stopImmediatePropagation(); void open(path, origin);
  }, true);
  document.addEventListener("pointerover", event => {
    const origin = event.target.closest?.(fileSelector);
    if (!origin?.closest(subagentSelector) || origin.contains(event.relatedTarget) || !overlay.hidden || document.querySelector(".agy-file-menu")) return;
    const path = localPath(origin);
    if (!path || !mediaPath(path)) return;
    clearTimeout(state.hoverTimer); const generation = ++state.hoverGeneration;
    state.hoverTimer = setTimeout(() => { if (origin.isConnected) void showHover(path, event.clientX, event.clientY, generation); }, 180);
  }, true);
  document.addEventListener("pointerout", event => {
    const origin = event.target.closest?.(fileSelector);
    if (!origin?.closest(subagentSelector) || origin.contains(event.relatedTarget)) return;
    clearTimeout(state.hoverTimer); state.hoverGeneration++;
    document.querySelector(".agy-file-popover")?.remove();
  }, true);
  document.addEventListener("pointerdown", event => { if (!event.target.closest(".agy-file-menu")) removeTransient(); }, true);
})();
