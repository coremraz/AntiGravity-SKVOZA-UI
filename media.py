"""Renderer patch for Antigravity 2.39.0's file QuickLook surface."""
from __future__ import annotations

from pathlib import Path

EXPECTED_SHA256 = "e7d4992fa2388334a410049d29fc81c5bde46bfb22c9da3bbec53568c87b51a0"
MARKER = "/* ANTIGRAVITY_FILE_QUICKLOOK_V1 */"

PANE_HELPERS = r'''
function agyInlineFile(path) {
  return typeof path === "string" && /^(?:file:\/\/\/|\/(?!\/)|[a-z]:[\\/])/i.test(path) ? fXb(path) : undefined;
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
    pane_start = "var s3d=({cascadeId:a,disableFocusOnBgClick:b,isBestOfNMode:c,errorCard:d})=>{var f="
    if source.count(pane_start) != 1:
        raise ValueError("Unsupported renderer bundle: conversation pane changed")
    source = source.replace(pane_start, pane_start.replace("var f=", "var agyWorkspace=MY(a),f="), 1)
    pane_root = '"data-quotable-pane-cascade-id":a,"data-media-drop-scope":""}'
    if source.count(pane_root) != 1:
        raise ValueError("Unsupported renderer bundle: conversation pane root changed")
    source = source.replace(pane_root, '"data-quotable-pane-cascade-id":a,"data-workspace-root":agyWorkspace?.toString(),"data-media-drop-scope":""}', 1)
    artifact_card = 'ref:x?D:void 0,"data-testid":"artifact-card",'
    artifact_tagged = 'ref:x?D:void 0,"data-testid":"artifact-card","data-file-uri":a.startsWith("file:")||(a.startsWith("/")&&!a.startsWith("//"))||/^[A-Za-z]:[\\\\/]/.test(a)?a:void 0,'
    if source.count(artifact_card) != 1:
        raise ValueError("Unsupported renderer bundle: artifact card changed")
    source = source.replace(artifact_card, artifact_tagged, 1)
    for before, after in [
        ("async function beb(a,b,c)", PANE_HELPERS + "async function beb(a,b,c)"),
        ('nb=new Map([["",Za]])', 'nb=new Map([["",Object.assign(Za,{agyDesktopFileProvider:true})]])'),
        ('let g,h=Rbb.test(a.path.split("#")', 'let g,agyMedia=agyPaneMedia(a,b,c?.conversationId),h=Rbb.test(a.path.split("#")'),
        ('if(g&&g.size>k)return', '''if(agyMedia && g && (g.size>20971520 || dI(KC(a))==="text")){
          try {
            const asset=await window.electronNative.fileActions.openPreview(a.toString());
            if(asset?.url){
              const kind=asset.mime.split("/")[0];
              return {type:"exists",data:{kind:"binary",blobUrl:asset.url,agyMediaKind:kind==="video"?"recording":kind,agySize:g.size},version:{mtime:g.mtime,size:g.size}};
            }
          } catch { /* The native viewer still handles files without a desktop preview. */ }
        }if(g&&g.size>k)return'''),
        ('E=(0,F.useMemo)(()=>dI(C),[C]);m=S1(C)', 'E=q?.data?.agyMediaKind??dI(C);m=S1(C)'),
        ('var ra=HC(sg(a)),ya=la(await ja(fetch(q.data.blobUrl)))',
         '''var ra=HC(sg(a));
         if(q.data.agyMediaKind){
           const original=la(await ja(u.get(l.authority).readFile(a,{conversationId:n,userInitiated:true})));
           la(await ja(H.downloadBlob(new Blob([original]),ra)));return;
         }var ya=la(await ja(fetch(q.data.blobUrl)))'''),
        ('[q,a,H]),K=m.get("enhancedFileViewer")', '[q,a,H,u,l,n]),K=m.get("enhancedFileViewer")'),
        ('da=K&&L==="image"&&!fa', 'agyDesktopImage=L==="image"&&agyPaneMedia(l,u.get(l.authority),n),da=(K||agyDesktopImage)&&L==="image"&&!fa'),
        ('blobUrl:t,textByteSize:r!==null?(new TextEncoder).encode(r).byteLength:null',
         'blobUrl:t,defaultPan:agyDesktopImage,textByteSize:q?.data?.agySize??(r!==null?(new TextEncoder).encode(r).byteLength:null)'),
        ('function nDd(a){var b=a.blobUrl,c=a.textByteSize;', 'function nDd(a){var b=a.blobUrl,c=a.textByteSize,agyDefaultPan=a.defaultPan;'),
        ('[k,l]=(0,F.useState)("annotate"),[m,n]', '[k,l]=(0,F.useState)(agyDefaultPan?"pan":"annotate"),[m,n]'),
        ('onMouseDownCapture:H,onClickCapture:R=>{D.current',
         'onMouseDownCapture:H,onDragStartCapture:R=>{if(R.target instanceof HTMLImageElement)R.preventDefault()},onClickCapture:R=>{D.current'),
        ('var W=V=>{h({x:T.x+(V.clientX-Q),y:T.y+(V.clientY-S)})},Y=()=>{',
         'var W=V=>{if(!(V.buttons&5)){Y();return}h({x:T.x+(V.clientX-Q),y:T.y+(V.clientY-S)})},Y=()=>{window.removeEventListener("blur",Y);'),
        ('E.current=Y;window.addEventListener("mousemove",W);window.addEventListener("mouseup",Y)',
         'E.current=Y;window.addEventListener("blur",Y);window.addEventListener("mousemove",W);window.addEventListener("mouseup",Y)'),
        ('var m=dN(b),[n,p]=', 'var agyNativeOpen=QZ(),agyInlineUri=agyInlineFile(d),m=dN(b),[n,p]='),
        ('if(z)return F.createElement(SG,{mediaType:"image",src:m,originalFilePath:d},F.createElement("img",{src:m,alt:c??""',
         'var agyOpen=agyInlineUri?ev=>{ev?.stopPropagation();(h||agyNativeOpen)(agyInlineUri)}:void 0;if(z)return F.createElement(SG,{mediaType:"image",src:m,originalFilePath:d},F.createElement("img",{src:m,"data-file-uri":agyInlineUri,...(agyOpen?vp(agyOpen):{}),alt:c??""'),
        ('ref:u,"data-carousel-media-src":B?A:void 0,...(f?C:\nvoid 0)',
         'ref:u,"data-file-uri":agyInlineUri,"data-carousel-media-src":B?A:void 0,...(f?(agyOpen?vp(agyOpen):C):void 0)'),
        ('function JWd({imageUrl:a,caption:b,title:c,cascadeId:d,compact:f=!1}){var [g,h]',
         'function JWd({imageUrl:a,caption:b,title:c,cascadeId:d,compact:f=!1}){var agyFeedOpen=QZ(d),agyFeedUri=agyInlineFile(a),[g,h]'),
        ('m+" full screen",onClick:k,onKeyDown:', 'm+" full screen",onClick:agyFeedUri?()=>agyFeedOpen(agyFeedUri):k,onKeyDown:'),
        ("var d=A$d(a,b,c),f=d?.childCascadeId,g=eO(f);",
         "var d=A$d(a,b,c),f=d?.childCascadeId,agySubWorkspace=MY(f),g=eO(f);"),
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
