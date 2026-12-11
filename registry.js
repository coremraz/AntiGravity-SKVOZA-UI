(() => {
  'use strict';
  if (window !== window.top || !window.electronNative?.fileActions) return;
  const rows = /* manifest rows */ [];
  function compileGlob(glob) {
    // Filename and model patterns use literal characters and a single wildcard syntax.
    const parts = glob.split(/\*+/).map(part => part.split('').map(c =>
      /^[a-z0-9]$/i.test(c) ? c : '\\u' + c.charCodeAt(0).toString(16).padStart(4,'0')
    ).join(''));
    return new RegExp('^' + parts.join('.*') + '$', 'i');
  }
  const entries = rows.map(row => ({ item: Object.freeze(row), test: compileGlob(row.match) }));
  const registry = {
    items(point, value) {
      const key = String(value ?? '');
      const leaf = key.split(/[\\/]/).pop();
      return entries.filter(e => e.item.point === point &&
        (e.test.test(leaf) || (point === 'subagentBadges' && e.test.test(key)))).map(e => e.item);
    },
    async invoke(item, file) {
      const entry = entries.find(e => e.item === item && item.action === 'pluginCommand');
      if (!entry || !navigator.userActivation.isActive) throw Error('Select the plugin command in the file menu');
      const target = Array.from(document.querySelectorAll('iframe')).find(frame => {
        try {
          const src = new URL(frame.src);
          return src.protocol === 'plugin:' && 'plugin://' + src.host === item.origin;
        } catch { return false; }
      });
      if (!target?.contentWindow) throw Error('Open the plugin panel first: ' + item.origin);
      const details = await window.electronNative.fileActions.inspect(file, { metadataOnly: true });
      target.contentWindow.postMessage({
        type: 'antigravity.local-ui.command', version: 1, command: item.command,
        arguments: { path: details.path },
      }, item.origin);
    },
  };
  Object.defineProperty(globalThis, 'agyLocalUI', { value: Object.freeze(registry) });
})();
