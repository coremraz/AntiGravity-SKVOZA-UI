'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const os = require('node:os');
const path = require('node:path');
const { rangeOf, mediaResponse, registerFileActions, typeOf, localPath } = require('../preview.cjs');
const { metadata } = require('../dimensions.cjs');

test('ranges, suffixes, HEAD, unsatisfiable and empty media', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'agy-range-'));
  t.after(() => fs.rm(dir, { recursive:true }));
  const file = path.join(dir,'данные #1.mp4');
  await fs.writeFile(file, '0123456789');
  const grant = { file, ...await fs.stat(file), mime:'video/mp4' };
  async function request(range, method='GET') {
    const req = new Request('https://test.invalid/', { method, headers: range ? {range} : {} });
    return mediaResponse(req, grant);
  }
  for (const [range,status,data] of [
    ['bytes=2-5',206,'2345'], ['bytes=-3',206,'789'], ['bytes=9-',206,'9'],
    ['bytes=0-1000',206,'0123456789'], [null,200,'0123456789'],
    ['bytes=10-',416,''], ['bytes=-0',416,''], ['bytes=2-1',416,''],
    ['bytes=0-1,4-5',416,''], ['bytes=',416,''],
  ]) {
    const r = await request(range);
    assert.equal(r.status, status);
    if (status === 416) assert.equal(r.headers.get('Content-Range'),'bytes */10');
    assert.equal(await r.text(),data);
  }
  const head = await request('bytes=2-5', 'HEAD');
  assert.equal(head.headers.get('Content-Range'),'bytes 2-5/10');
  assert.equal(head.headers.get('Content-Length'),'4');
  assert.equal(await head.text(),'');
  assert.equal(rangeOf('bytes=0-',0), null);
  await fs.writeFile(file, 'a newer version');
  assert.equal((await request()).status,410);
});

test('bridge binds streams to their Hub, limits content and confirms opening in the OS', async t => {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(),'agy-file-'));
  t.after(() => fs.rm(dir,{recursive:true}));
  const file = path.join(dir,'sample.mp4');
  await fs.writeFile(file,'test');
  let handler, stream, copied, opened, answer=0;
  const origin='https://127.0.0.1:23456';
  const sender={ getURL:()=>origin+'/chat', isDestroyed:()=>false };
  const main={ sender, senderFrame:{url:origin+'/'}, top:true };
  registerFileActions({
    ipcMain:{handle:(_,h)=>handler=h}, protocol:{handle:(_,h)=>stream=h},
    clipboard:{writeText:s=>copied=s}, nativeImage:{}, shell:{openPath:async s=>{opened=s;return '';}},
    dialog:{showMessageBox:async ()=>({response:answer})},
  },{isLocalHubTopFrame:e=>e.top, baseUrl:()=>origin, useWsl:()=>false});
  await assert.rejects(handler({...main,top:false},'inspect',file));
  await assert.rejects(handler({...main,senderFrame:{url:'https://example.com/'}},'inspect',file));
  await handler(main,'copy',file,true,dir);
  assert.equal(copied,'sample.mp4');
  await handler(main,'open',file);
  assert.equal(opened,file);
  const unknown=path.join(dir,'sample.bin');
  await fs.writeFile(unknown,'test');
  await handler(main,'open',unknown);
  assert.equal(opened,file);
  answer=1;
  await handler(main,'open',unknown);
  assert.equal(opened,unknown);
  const {url}=await handler(main,'preview',file);
  const req=new Request(url,{headers:{range:'bytes=0-0'}});
  Object.defineProperty(req,'initiatorOrigin',{value:'https://example.com/'});
  assert.equal((await stream(req)).status,404);
  const allowed=new Request(url,{headers:{range:'bytes=0-0'}});
  Object.defineProperty(allowed,'initiatorOrigin',{value:origin});
  assert.equal(await (await stream(allowed)).text(),'t');
  const picture=path.join(dir,'sample.png');
  const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64');
  await fs.writeFile(picture,png);
  const image=await handler(main,'preview',picture);
  assert.equal(image.mime,'image/png');
  assert.deepEqual(Buffer.from(image.bytes),png);
  assert.equal(image.url,undefined);
  await assert.rejects(handler({...main,top:false},'preview',picture));
  assert.equal((await handler(main,'preview',unknown)).url,null);
  assert.equal(typeOf('render.blend').kind,'other');
  assert.equal(typeOf('active.svg').kind,'other');
  assert.throws(()=>localPath('https://elsewhere/clip'));
  assert.throws(()=>localPath('relative.zip'));
  if(process.platform==='win32') assert.throws(()=>localPath('C:\\folder\\file:stream'));
});

test('large sparse PNG reads dimensions from its header', async t=>{
  const dir=await fs.mkdtemp(path.join(os.tmpdir(),'agy-dims-'));
  t.after(()=>fs.rm(dir,{recursive:true}));
  const file=path.join(dir,'large.png');
  const header=Buffer.alloc(32);
  header.writeUInt32BE(0x89504e47);
  header.writeUInt32BE(3000,16); header.writeUInt32BE(2000,20);
  await fs.writeFile(file,header);
  await fs.truncate(file,64*1024*1024);
  assert.deepEqual(await metadata(file,'image/png',64*1024*1024),{width:3000,height:2000});
});
