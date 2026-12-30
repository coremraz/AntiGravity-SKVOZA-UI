'use strict';

const fs = require('node:fs/promises');
const path = require('node:path');
const { fileURLToPath } = require('node:url');
const { Readable } = require('node:stream');
const { randomUUID } = require('node:crypto');

const types = Object.freeze({
  jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', gif: 'image/gif',
  webp: 'image/webp', avif: 'image/avif', bmp: 'image/bmp', tif: 'image/tiff',
  tiff: 'image/tiff', heic: 'image/heic', ico: 'image/x-icon',
  mp4: 'video/mp4', m4v: 'video/mp4', mov: 'video/quicktime', mkv: 'video/x-matroska',
  webm: 'video/webm', ogv: 'video/ogg', avi: 'video/x-msvideo', mpeg:'video/mpeg', mpg:'video/mpeg',
  mp3: 'audio/mpeg', m4a: 'audio/mp4', aac: 'audio/aac', ogg: 'audio/ogg',
  opus: 'audio/ogg', wav: 'audio/wav', flac: 'audio/flac', weba:'audio/webm',
});

function localPath(input) {
  if (typeof input !== 'string' || /[\0\r\n]/.test(input)) throw Error('Invalid local path');
  const file = /^file:/i.test(input) ? fileURLToPath(input) : input;
  if (process.platform === 'win32') {
    if (!/^[a-z]:[\\/]/i.test(file) || file.slice(2).includes(':') ||
        /(?:^|[\\/])(?:con|prn|aux|nul|com[0-9]|lpt[0-9])(?:\.|[\\/]|$)/i.test(file)) {
      throw Error('Select a file on a local drive');
    }
  }
  if (!path.isAbsolute(file) || file.includes('\0')) throw Error('An absolute path is required');
  return path.normalize(file);
}

function typeOf(file) {
  const ext = path.extname(file).slice(1).toLowerCase();
  const mime = Object.hasOwn(types, ext) ? types[ext] : 'application/octet-stream';
  return { mime, kind: mime.split('/')[0] === 'application' ? 'other' : mime.split('/')[0] };
}

function rangeOf(header, size) {
  if (header == null) return { start: 0, end: size - 1, partial: false };
  const match = /^bytes=(\d*)-(\d*)$/i.exec(header.trim());
  if (!match || !size || (!match[1] && !match[2])) return null;
  const left = Number(match[1]), right = Number(match[2]);
  if (!Number.isSafeInteger(left) || !Number.isSafeInteger(right)) return null;
  const start = match[1] ? left : Math.max(0, size - right);
  const end = match[1] && match[2] ? Math.min(right, size - 1) : size - 1;
  return start <= end && start < size ? { start, end, partial: true } : null;
}

function sameFile(stat, expected) {
  return stat.isFile() && stat.dev === expected.dev && stat.ino === expected.ino &&
    stat.size === expected.size && stat.mtimeMs === expected.mtimeMs;
}

// Only called for ordinary, size-limited raster images. Read from the same
// descriptor we checked and never grow the buffer if a writer appends data.
async function imageBytes(file, expected) {
  const handle = await fs.open(file, 'r');
  try {
    if (!sameFile(await handle.stat(), expected)) throw Error('Image changed');
    const bytes = new Uint8Array(expected.size);
    for (let offset = 0; offset < bytes.length;) {
      const { bytesRead } = await handle.read(bytes, offset, bytes.length - offset, offset);
      if (!bytesRead) throw Error('Incomplete image');
      offset += bytesRead;
    }
    if (!sameFile(await handle.stat(), expected)) throw Error('Image changed');
    return bytes.buffer;
  } finally {
    await handle.close();
  }
}

async function mediaResponse(req, grant) {
  if (!grant) return new Response(null, { status: 404 });
  if (!['GET', 'HEAD'].includes(req.method)) return new Response(null, { status: 405 });
  let handle;
  try {
    handle = await fs.open(grant.file, 'r');
    const stat = await handle.stat();
    if (!sameFile(stat, grant)) {
      return new Response(null, { status: 410 });
    }
    const span = rangeOf(req.headers.get('range'), stat.size);
    const headers = {
      'Accept-Ranges': 'bytes', 'Content-Type': grant.mime, 'Cache-Control': 'no-store',
      'Content-Security-Policy': "default-src 'none'; sandbox", 'X-Content-Type-Options': 'nosniff',
    };
    if (!span) {
      headers['Content-Range'] = 'bytes */' + stat.size;
      return new Response(null, { status: 416, headers });
    }
    const { start, end, partial } = span;
    headers['Content-Length'] = String(end - start + 1);
    if (partial) headers['Content-Range'] = 'bytes ' + start + '-' + end + '/' + stat.size;
    let body = null;
    if (req.method === 'GET' && stat.size) {
      const stream = handle.createReadStream({ start, end, autoClose: true, signal: req.signal });
      body = Readable.toWeb(stream);
      handle = null; // The stream owns the descriptor, including on cancellation.
    }
    return new Response(body, { status: partial ? 206 : 200, headers });
  } catch {
    return new Response(null, { status: 404 });
  } finally {
    if (handle) await handle.close();
  }
}

const SCHEME = 'agy-local-preview';
function registerFileActions(electron, { isLocalHubTopFrame, baseUrl, useWsl }) {
  const { ipcMain, protocol, nativeImage, shell, dialog, clipboard } = electron;
  const grants = new Map();
  function remember(sender, origin, file, stat, mime) {
    // Drop stale capabilities first, then bound storage even across closed windows.
    for (const [id, g] of grants) if (g.sender.isDestroyed() || g.expires < Date.now()) grants.delete(id);
    while (grants.size >= 256) grants.delete(grants.keys().next().value);
    const id = randomUUID();
    grants.set(id, { sender, origin, file, mime, size: stat.size, mtimeMs: stat.mtimeMs,
      dev: stat.dev, ino: stat.ino, expires: Date.now() + 6 * 3600000 });
    return SCHEME + '://media/' + id;
  }
  protocol.handle(SCHEME, req => {
    const url = new URL(req.url);
    const grant = url.hostname === 'media' && grants.get(url.pathname.slice(1));
    if (!grant || grant.sender.isDestroyed() || grant.expires < Date.now() ||
        baseUrl() !== grant.origin || new URL(grant.sender.getURL()).origin !== grant.origin ||
        (req.initiatorOrigin && req.initiatorOrigin !== grant.origin)) {
      return new Response(null, { status: 404 });
    }
    grant.expires = Date.now() + 6 * 3600000;
    return mediaResponse(req, grant);
  });
  ipcMain.handle('local-ui:file', async (event, action, input, option, root) => {
    const origin = baseUrl();
    if (!isLocalHubTopFrame(event) || !origin || new URL(event.senderFrame.url).origin !== origin ||
        useWsl()) throw Error('Local desktop files are unavailable in this window');
    const file = localPath(input);
    if (action === 'copy') {
      let value = file;
      if (option) {
        value = path.relative(localPath(root), file) || '.';
        if (path.isAbsolute(value)) throw Error('The file is on a different drive');
      }
      clipboard.writeText(value);
      return;
    }
    const resolved = localPath(await fs.realpath(file));
    const stat = await fs.stat(resolved);
    if (action === 'reveal') { shell.showItemInFolder(file); return; }
    if (action === 'open') {
      const associatedDocument = value => typeOf(value).kind !== 'other' ||
        /\.(?:pdf|txt|md|zip|7z|rar|tar|gz|blend|psd|kra|xcf|docx|xlsx|pptx|csv)$/i.test(value);
      if (!stat.isDirectory() && !(associatedDocument(file) && associatedDocument(resolved))) {
        const answer = await dialog.showMessageBox({
          type: 'question', buttons: ['Отмена', 'Открыть'], defaultId: 0, cancelId: 0,
          message: 'Открыть этот файл в системном приложении?', detail: file,
        });
        if (answer.response !== 1) return;
      }
      const error = await shell.openPath(file);
      if (error) throw Error(error);
      return;
    }
    if (!['inspect', 'preview'].includes(action)) throw Error('Unknown file action');
    const { mime, kind } = typeOf(resolved);
    const meta = { path: file, name: path.basename(file), size: stat.size, kind, mime };
    if (!stat.isFile()) return action === 'inspect' ? { ...meta, kind: 'other' } : { url: null };
    const readDimensions = () => require('./dimensions.cjs').metadata(resolved, mime, stat.size);
    const thumbnail = async (side) => {
      if (meta.width && meta.height) side = Math.min(side, Math.max(meta.width, meta.height));
      if (process.platform === 'linux') {
        const os = require('node:os');
        const execFile = require('node:util').promisify(require('node:child_process').execFile);
        const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'agy-thumb-'));
        const output = path.join(dir,'thumb.png');
        try {
          await execFile('gdk-pixbuf-thumbnailer', ['-s', String(side), resolved, output], {timeout:10000});
          if ((await fs.stat(output)).size > 12*1024*1024) return null;
          return 'data:image/png;base64,' + (await fs.readFile(output)).toString('base64');
        } finally { await fs.rm(dir,{recursive:true,force:true}); }
      }
      const thumb = await nativeImage.createThumbnailFromPath(resolved, { width: side, height: side });
      return thumb.isEmpty() ? null : thumb.toDataURL();
    };
    if (action === 'inspect') {
      if (kind === 'image' || mime === 'video/mp4' || mime === 'video/quicktime' || mime === 'audio/mp4') {
        Object.assign(meta, await readDimensions());
      }
      if (kind === 'image' && !option?.metadataOnly) {
        try { meta.previewUrl = await thumbnail(384); } catch { /* OS has no thumbnail handler */ }
      }
      return meta;
    }
    if (kind === 'other') return { url: null, mime };
    if (kind === 'image') Object.assign(meta, await readDimensions());
    if (kind === 'image' && (stat.size > 20 * 1024 * 1024 || meta.width * meta.height > 32000000 ||
        ['image/tiff','image/heic'].includes(mime))) {
      return { url: await thumbnail(1600), mime: 'image/png' };
    }
    // Hub's img-src accepts blob: but does not allow the media scheme.
    if (kind === 'image') return { bytes: await imageBytes(resolved, stat), mime };
    return { url: remember(event.sender, origin, resolved, stat, mime), mime };
  });
}

module.exports = { SCHEME, registerFileActions, rangeOf, mediaResponse, typeOf, localPath };
