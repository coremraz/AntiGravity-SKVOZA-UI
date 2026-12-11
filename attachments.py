"""Local file path mentions for the Antigravity 2.39.0 composer."""
from __future__ import annotations
import hashlib
from pathlib import Path

SOURCE_SHA256 = "e7d4992fa2388334a410049d29fc81c5bde46bfb22c9da3bbec53568c87b51a0"

class AttachmentPatchError(RuntimeError):
    pass

_ORIGINAL_SELECTOR = r'''function pUb(a){var b=a.name,c=a.type,d=a.size;if(Cy(b,c)||Ey(b,c))return d>10485760?My(a):void 0;if(a_a(b,c))return d>20971520?My(a):void 0;if(Dy(b,c))return d>1048576?My(a):void 0;if(!/^(image|audio|video)\//i.test(c)&&!oUb.test(b))return d>20971520?My(a):void 0}'''
_MENTION_CONSTRUCTOR = 'constructor(a,b){super("@","contextScopeItemMention",a,b)}static getType()'
_MENTION_DECORATOR = '''constructor(a,b){super("@","contextScopeItemMention",a,b)}createDOM(){let a=super.createDOM();try{let b=Mf(I.ContextScopeItemSchema,String(this.getLatest().__data?.data||""));if(b.scopeItem.case==="file")agyDecorateFileChip(a,b.scopeItem.value.absoluteUri)}catch{}return a}static getType()'''

_PATH_SELECTOR = Path(__file__).with_name("attachment_runtime.js").read_text(encoding="utf-8")
_DROP = "var v=Array.from(q),u=v.flatMap(y=>pUb(y)??[]);if(u.length>0&&h?.(u)&&(v=v.filter(y=>!pUb(y)),v.length===0))return;"
_ROUTED_DROP = """var v=Array.from(q);
if(h){
  const refs=new Map();
  for(const file of v){const path=pUb(file,c);if(path)refs.set(file,path);}
  if(refs.size){
    // Lexical may create its DOM nodes synchronously during h().
    for(const [file,path] of refs)agyRememberReference(path,file);
    if(h([...refs.values()]))v=v.filter(file=>!refs.has(file));
    if(!v.length)return;
  }
}"""

def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise AttachmentPatchError(f"{label}: expected one exact target, found {count}")
    return source.replace(old, new, 1)

def transform(source: str) -> str:
    if hashlib.sha256(source.encode("utf-8")).hexdigest() != SOURCE_SHA256:
        raise AttachmentPatchError("attachments patch requires the unmodified Antigravity 2.39.0 main.js")
    if "function agyInstallReferenceDropMode(" in source:
        raise AttachmentPatchError("attachments patch is already applied")
    source = _replace_once(source, _ORIGINAL_SELECTOR, _PATH_SELECTOR, "local path mention selector")
    source = _replace_once(source, _DROP, _ROUTED_DROP, "composer drop partition")
    return _replace_once(source, _MENTION_CONSTRUCTOR, _MENTION_DECORATOR, "Lexical file mention decorator")
