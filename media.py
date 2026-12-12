"""Renderer patch for Antigravity 2.40.0's file QuickLook surface."""
from __future__ import annotations

from pathlib import Path

EXPECTED_SHA256 = "a6b3efbc4b393dcf85219a31d66e27cedc233cfc83312e1e9765db76b4fb37e8"
MARKER = "/* ANTIGRAVITY_FILE_QUICKLOOK_V1 */"

PANE_HELPERS = r'''
function agyInlineFile(path) {
  return typeof path === "string" && /^(?:file:\/\/\/|\/(?!\/)|[a-z]:[\\/])/i.test(path) ? w0b(path) : undefined;
}
function agyPaneMedia(uri, provider, conversationId) {
  return window.electronNative?.fileActions && provider?.agyDesktopFileProvider &&
    (!conversationId || provider.isLocalConversation(conversationId)) &&
    uri.scheme === "file" && !uri.authority &&
    /\.(?:png|jpe?g|gif|webp|bmp|heic|tiff?|avif|ico|mp4|mov|m4v|webm|mkv|avi|mpe?g|ogv|mp3|wav|m4a|ogg|weba|opus|aac|flac)$/i.test(uri.path);
}
'''


def transform(source: str) -> str:
    if MARKER in source:
        return source
    # Both interactive IconPillCore branches hold the normalized URI in N.
    chip = '"data-uri":N,"data-quotable-inline":"true"'
    tagged = '"data-uri":N,"data-file-uri":N.startsWith("file:")||(N.startsWith("/")&&!N.startsWith("//"))||/^[A-Za-z]:[\\\\/]/.test(N)?N:void 0,"data-quotable-inline":"true"'
    if source.count(chip) != 2:
        raise ValueError("Unsupported renderer bundle: IconPillCore changed")
    source = source.replace(chip, tagged)
    pane_start = "var L6d=({cascadeId:a,disableFocusOnBgClick:b,isBestOfNMode:c,errorCard:d})=>{var f="
    if source.count(pane_start) != 1:
        raise ValueError("Unsupported renderer bundle: conversation pane changed")
    source = source.replace(pane_start, pane_start.replace("var f=", "var agyWorkspace=LY(a),f="), 1)
    pane_root = '"data-quotable-pane-cascade-id":a,'
    if source.count(pane_root) != 1:
        raise ValueError("Unsupported renderer bundle: conversation pane root changed")
    source = source.replace(pane_root, '"data-quotable-pane-cascade-id":a,"data-workspace-root":agyWorkspace?.toString(),', 1)
    artifact_card = 'ref:x?E:void 0,"data-testid":"artifact-card",'
    artifact_tagged = 'ref:x?E:void 0,"data-testid":"artifact-card","data-file-uri":a.startsWith("file:")||(a.startsWith("/")&&!a.startsWith("//"))||/^[A-Za-z]:[\\\\/]/.test(a)?a:void 0,'
    if source.count(artifact_card) != 1:
        raise ValueError("Unsupported renderer bundle: artifact card changed")
    source = source.replace(artifact_card, artifact_tagged, 1)
    for before, after in [
        ("async function Rgb(a,b,c,d=\"\")", PANE_HELPERS + "async function Rgb(a,b,c,d=\"\")"),
        ('sb=new Map([["",kb]])', 'sb=new Map([["",Object.assign(kb,{agyDesktopFileProvider:true})]])'),
        ('let h,k=iC(a.toString(),d),l=Feb.test(a.path.split("#")', 'let h,agyMedia=!d&&agyPaneMedia(a,b,c?.conversationId),k=iC(a.toString(),d),l=Feb.test(a.path.split("#")'),
        ('if(h&&h.size>d)return', '''if(agyMedia && h && (h.size>20971520 || fI(Tg.extname(a))==="text")){
          try {
            const asset=await window.electronNative.fileActions.openPreview(a.toString());
            if(asset?.url){
              const kind=asset.mime.split("/")[0];
              return {type:"exists",data:{kind:"binary",blobUrl:asset.url,agyMediaKind:kind==="video"?"recording":kind,agySize:h.size},version:{mtime:h.mtime,size:h.size}};
            }
          } catch { /* The native viewer still handles files without a desktop preview. */ }
        }if(h&&h.size>d)return'''),
        ('E=(0,F.useMemo)(()=>fI(D),[D]);m=Z1(D)', 'E=r?.data?.agyMediaKind??fI(D);m=Z1(D)'),
        ('var sa=NC(Cg(a)),ta=oa(await ia(fetch(r.data.blobUrl)))',
         '''var sa=NC(Cg(a));
         if(r.data.agyMediaKind){
           const original=oa(await ia(x.get(l.authority).readFile(iC(a,p),{conversationId:n,userInitiated:true})));
           oa(await ia(K.downloadBlob(new Blob([original]),sa)));return;
         }var ta=oa(await ia(fetch(r.data.blobUrl)))'''),
        ('[r,a,K]),M=m.get("enhancedFileViewer")', '[r,a,K,x,l,n,p]),M=m.get("enhancedFileViewer")'),
        ('ea=M&&N==="image"&&!fa', 'agyDesktopImage=!p&&N==="image"&&agyPaneMedia(l,x.get(l.authority),n),ea=(M||agyDesktopImage)&&N==="image"&&!fa'),
        ('blobUrl:v,textByteSize:t!==\nnull?(new TextEncoder).encode(t).byteLength:null',
         'blobUrl:v,defaultPan:agyDesktopImage,textByteSize:r?.data?.agySize??(t!==null?(new TextEncoder).encode(t).byteLength:null)'),
        ('function VFd(a){var b=a.blobUrl,c=a.textByteSize;', 'function VFd(a){var b=a.blobUrl,c=a.textByteSize,agyDefaultPan=a.defaultPan;'),
        ('[k,l]=(0,F.useState)("annotate"),[m,n]', '[k,l]=(0,F.useState)(agyDefaultPan?"pan":"annotate"),[m,n]'),
        ('onMouseDownCapture:I,onClickCapture:P=>{E.current',
         'onMouseDownCapture:I,onDragStartCapture:R=>{if(R.target instanceof HTMLImageElement)R.preventDefault()},onClickCapture:P=>{E.current'),
        ('var W=V=>{h({x:T.x+(V.clientX-R),y:T.y+(V.clientY-S)})},Z=()=>{',
         'var W=V=>{if(!(V.buttons&5)){Z();return}h({x:T.x+(V.clientX-R),y:T.y+(V.clientY-S)})},Z=()=>{window.removeEventListener("blur",Z);'),
        ('D.current=Z;window.addEventListener("mousemove",W);window.addEventListener("mouseup",Z)',
         'D.current=Z;window.addEventListener("blur",Z);window.addEventListener("mousemove",W);window.addEventListener("mouseup",Z)'),
        ('var m=pN(b),[n,p]=', 'var agyNativeOpen=UZ(),agyInlineUri=agyInlineFile(d),m=pN(b),[n,p]='),
        ('if(z)return F.createElement(TG,{mediaType:"image",src:m,originalFilePath:d},F.createElement("img",{src:m,alt:c??""',
         'var agyOpen=agyInlineUri?ev=>{ev?.stopPropagation();(h||agyNativeOpen)(agyInlineUri)}:void 0;if(z)return F.createElement(TG,{mediaType:"image",src:m,originalFilePath:d},F.createElement("img",{src:m,"data-file-uri":agyInlineUri,...(agyOpen?$o(agyOpen):{}),alt:c??""'),
        ('ref:u,"data-carousel-media-src":B?A:void 0,...(f?D:void 0)',
         'ref:u,"data-file-uri":agyInlineUri,"data-carousel-media-src":B?A:void 0,...(f?(agyOpen?$o(agyOpen):D):void 0)'),
        ('function NZd({imageUrl:a,caption:b,title:c,cascadeId:d,compact:f=!1}){var [g,h]',
         'function NZd({imageUrl:a,caption:b,title:c,cascadeId:d,compact:f=!1}){var agyFeedOpen=UZ(d),agyFeedUri=agyInlineFile(a),[g,h]'),
        ('m+" full screen",onClick:k,onKeyDown:', 'm+" full screen",onClick:agyFeedUri?()=>agyFeedOpen(agyFeedUri):k,onKeyDown:'),
        ("var d=bde(a,b,c),f=d?.childCascadeId,g=qO(f);",
         "var d=bde(a,b,c),f=d?.childCascadeId,agySubWorkspace=LY(f),g=qO(f);"),
        ('"data-testid":"subagent-tab-conversation","data-cascade-id":f,',
         '"data-testid":"subagent-tab-conversation","data-cascade-id":f,"data-workspace-root":agySubWorkspace?.toString(),'),
        ('"data-testid":"feed-image-preview-trigger","aria-label":',
         '"data-testid":"feed-image-preview-trigger","data-file-uri":typeof a==="string"&&/^file:/i.test(a)?a:void 0,"aria-label":'),
    ]:
        if source.count(before) != 1:
            raise ValueError(f"Missing renderer entry point: {before}")
        source = source.replace(before, after, 1)
    runtime = Path(__file__).with_name("media_runtime.js").read_text(encoding="utf-8")
    # The installer verifies the bundle's SHA-256. This further rejects a
    # truncated bundle while allowing inner IIFEs used by the minifier.
    if not source.rstrip().endswith("}).call(this);"):
        raise ValueError("Unsupported renderer bundle shape")
    return source + "\n" + MARKER + "\n" + runtime + "\n"
