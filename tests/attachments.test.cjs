// test_attachments.py inserts the release's actual codecs, mention serialization and callback.
const assert = require("node:assert/strict");
const events = new Map(), payloads = [], inline = [], inspected = [];
global.window = global;
window.addEventListener = (name, fn) => events.set(name,fn);
window.electronNative = { fileActions:{ inspect:async path=>{inspected.push(path);return {};} } };
global.document = {createElement:()=>({}),head:{append(){}}};
const My = file => file.path, BC = path => new URL("file:///"+path);
const Dc = (schema,value)=>value, I={ContextScopeItemSchema:{}};
const oz = (editor, mention) => payloads.push(mention);
const Hb={current:{}}, LMb=()=>true, mr=async()=>undefined;
/*CODECS*/
/*MENTION*/
const h=/*HANDLE*/;
/*RUNTIME*/
function drop(q,c=true){
  /*DROP*/
  inline.push(...v);
}
function file(path,type,size){
  return {path,name:path.split("/").pop(),type,size,
    arrayBuffer(){throw Error("reference tried to read bytes");}};
}
const first=file("C:/one/сцена.blend","application/octet-stream",7);
const second=file("D:/two/сцена.blend","application/octet-stream",22);
const picture=file("C:/art/image.png","image/png",42);
const huge=file("C:/art/big.mp4","video/mp4",20*1048576+1);
const zip=file("C:/art/data.zip","application/zip",100);
const bin=file("C:/art/small.bin","application/octet-stream",100);
const threshold=file("C:/art/edge.mp4","video/mp4",20*1048576);
drop([first,picture,second,huge,zip,bin,threshold]);
assert.deepEqual(inline,[picture,threshold]);
assert.deepEqual(payloads.map(p=>p.scopeItem.value.absoluteUri),
  [first,second,huge,zip,bin].map(f=>String(BC(f.path))));
assert.ok(payloads.every(p=>p.scopeItem.case==="file"));
assert.deepEqual(inspected,[first.path,second.path,huge.path,zip.path,bin.path]);
assert.equal(pUb(file("C:/notes.txt","text/plain",55)),undefined);
assert.equal(pUb(file("C:/notes.txt","text/plain",1048577)),"C:/notes.txt");
assert.equal(pUb(threshold,false),threshold.path);
events.get("drop")({altKey:true}); drop([picture]); assert.equal(payloads.at(-1).scopeItem.value.absoluteUri,String(BC(picture.path)));
const mockChip=()=>({dataset:{},setAttribute(key,v){this[key]=v;},getAttribute(key){return this[key];}});
const left=mockChip(), right=mockChip(), ordinary=mockChip();
agyDecorateFileChip(left,String(BC(first.path))); agyDecorateFileChip(right,String(BC(second.path)));
assert.ok(left.title.startsWith(first.path)); assert.ok(right.title.startsWith(second.path));
assert.equal(left.dataset.agyLocalFileMeta,"7 B"); assert.equal(right.dataset.agyLocalFileMeta,"22 B");
assert.equal(ordinary.title,undefined);
