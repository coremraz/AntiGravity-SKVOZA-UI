'use strict';

const fs = require('node:fs/promises');

async function read(handle, offset, length) {
  const buffer = Buffer.alloc(length);
  const { bytesRead } = await handle.read(buffer, 0, length, offset);
  return buffer.subarray(0, bytesRead);
}

function raster(b, mime) {
  if (mime === 'image/png' && b.readUInt32BE(0) === 0x89504e47) {
    return { width: b.readUInt32BE(16), height: b.readUInt32BE(20) };
  }
  if (mime === 'image/gif' && b.toString('ascii', 0, 3) === 'GIF') {
    return { width: b.readUInt16LE(6), height: b.readUInt16LE(8) };
  }
  if (mime === 'image/bmp' && b.toString('ascii', 0, 2) === 'BM' && b.readUInt32LE(14) >= 40) {
    return { width: b.readUInt32LE(18), height: Math.abs(b.readInt32LE(22)) };
  }
  if (mime === 'image/webp' && b.toString('ascii', 8, 12) === 'WEBP') {
    switch (b.toString('ascii', 12, 16)) {
      case 'VP8X': return { width: 1 + b.readUIntLE(24, 3), height: 1 + b.readUIntLE(27, 3) };
      case 'VP8 ': return { width: b.readUInt16LE(26) & 16383, height: b.readUInt16LE(28) & 16383 };
      case 'VP8L': {
        const n = b.readUInt32LE(21);
        return { width: 1 + (n & 16383), height: 1 + ((n >>> 14) & 16383) };
      }
    }
  }
  if (mime === 'image/jpeg' && b.readUInt16BE(0) === 0xffd8) {
    let at = 2;
    while (at + 8 < b.length && b[at++] === 255) {
      while (b[at] === 255) at++;
      const marker = b[at++];
      if (marker === 0xda || marker === 0xd9) break;
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4,0xc8,0xcc].includes(marker)) {
        return { width: b.readUInt16BE(at+5), height: b.readUInt16BE(at+3) };
      }
      const size = b.readUInt16BE(at);
      if (size < 2) break;
      at += size;
    }
  }
  return {};
}

// Seek over mdat (which can be gigabytes). Only headers of known boxes are read.
async function movie(handle, size) {
  const result = {};
  let boxes = 0;
  async function visit(start, limit, parent) {
    for (let at = start; at + 8 <= limit && ++boxes <= 128;) {
      const b = await read(handle, at, Math.min(128, limit - at));
      const name = b.toString('latin1', 4, 8);
      let n = b.readUInt32BE(), h = 8;
      if (n === 1) { n = Number(b.readBigUInt64BE(8)); h = 16; }
      if (n === 0) n = limit - at;
      if (!Number.isSafeInteger(n) || n < h || at + n > limit) break;
      const v1 = b[h] === 1;
      if ((parent === '' && name === 'moov') || (parent === 'moov' && name === 'trak')) {
        await visit(at+h, at+n, name);
      } else if (parent === 'moov' && name === 'mvhd' && n >= h+(v1?32:20)) {
        const scale = b.readUInt32BE(h+(v1?20:12));
        const ticks = v1 ? Number(b.readBigUInt64BE(h+24)) : b.readUInt32BE(h+16);
        if (scale && Number.isSafeInteger(ticks)) result.duration = Math.round(ticks / scale * 1000) / 1000;
      } else if (parent === 'trak' && name === 'tkhd' && n >= h+(v1?96:84)) {
        const off = h+(v1?88:76);
        const width = b.readUInt32BE(off) >>> 16, height = b.readUInt32BE(off+4) >>> 16;
        if (width && height && !result.width) Object.assign(result, { width, height });
      }
      at += n;
    }
  }
  await visit(0, size, '');
  return result;
}

async function metadata(file, mime, size) {
  let handle;
  try {
    handle = await fs.open(file, 'r');
    return mime.startsWith('image/')
      ? raster(await read(handle, 0, Math.min(size, 128 * 1024)), mime)
      : await movie(handle, size);
  } catch {
    return {};
  } finally {
    if (handle) await handle.close();
  }
}

module.exports = { metadata };
