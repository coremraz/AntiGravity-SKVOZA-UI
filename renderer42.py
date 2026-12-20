"""Second renderer layout, first seen in Desktop 2.42. Selected by code, not version."""
import re
from pathlib import Path

import attachments
import media
import models

MARK = 'function RJe({conversationId:a,title:b,subtitle:c,loading:d,canceled:f})'
DEPENDENCIES = {
    "file references": ["function jy(a){return window.electronNative", "function bD(a){var b=",
                        "function e3a(a,b){a=a.slice", 'var J2a=["video/webm"', "Sf(J.ContextScopeItemSchema"],
    "model badges": ["J.Model[J.Model.UNSPECIFIED]", "function Sd(a,b){if(!a)return{startIndex:",
                     "a=>{var b=(0,H.useContext)(UI)", "WI=\na=>", "Li=a=>a;", "var Ii={getState:",
                     "var Gl=(a,b,...c)=>{var d=b.selector", "Efb=a=>a.userStatus?.cascadeModelConfigData",
                     "getCascadeTrajectoryGeneratorMetadata(Ec(Oga,", "rgc=a=>Fl(b=>",
                     'useContext)(Iz);if(!a)throw Error("useAgentServiceContext'],
    "media viewer": ["var YX=(...a)=>", "var B0=a=>", "function uo(a){return{role:",
                     "function w9b(a){var b=a.trim()", "function $I(a){a=a.toLowerCase();",
                     "Cg.extname(", "isLocalConversation=", "function CC(a,b)", "function pWd(a)"],
}


def rename(src, names):
    # Simultaneous substitution: the new React name H used to denote a schema.
    return re.sub(r"(?<![\w$])[\w$]+(?![\w$])", lambda m: names.get(m[0], m[0]), src)


def attachment_rules():
    names = dict(BYb="n2b", gy="Zx", iy="ay", hy="$x", qy="jy", a0a="s3a", AYb="m2b",
                 V_a="e3a", I_a="J2a", IC="bD", Vf="Sf", H="J")
    for before, after, label, count in attachments.rules():
        if label == "composer drop partition":
            before = 'var v=Array.from(r),x=v.flatMap(A=>n2b(A)??[]);if(x.length>0&&h?.(x)&&(v=v.filter(A=>!n2b(A)),v.length===0))return;'
            after = after.replace('Array.from(q)', 'Array.from(r)')
        yield rename(before, names), rename(after, names), label, count


def model_rules():
    runtime = Path(__file__).with_name("model_runtime.js").read_text(encoding="utf-8")
    runtime = rename(runtime, dict(H="J", F="H", Ud="Sd", bI="WI", sm="Gl", tj="Ii", zj="Li",
                                   g8b="rgc", Nz="Iz", rm="Fl", Ubb="Efb"))
    yield MARK, models.MARKER + "\n" + runtime + "\n" + MARK, "model badge runtime insertion", 1
    card = 'H.createElement("span",{"data-testid":"coordinator-card-title",title:z,className:"text-base truncate flex-1 min-w-0"},z)'
    yield card, card + ',H.createElement(agyActualModelBadge,{conversationId:a})', "coordinator subagent card", 1
    ref = 'H.createElement("span",{className:B},y),l&&H.createElement(KZd,{neon:u,running:d})'
    yield ref, ref.replace(',l&&', ',H.createElement(agyActualModelBadge,{conversationId:a,compact:!0}),l&&'), "regular subagent", 1
    header = 'Pue=({panelScope:a,tabId:b})=>{b=Kue(a,b);a=b?.title;b=rgc(b?.childCascadeId)?.toolSummary;'
    yield header, header.replace('a=b?.title;', 'var agyChild=b?.childCascadeId;a=b?.title;'), "subagent id", 1
    title = 'H.createElement("span",{"data-testid":"subagent-tab-header-title",title:a,className:"min-w-0 truncate font-medium"},a)'
    yield title, title.replace('font-medium"},a)', 'font-medium flex items-center gap-1"},H.createElement("span",{className:"truncate"},a),H.createElement(agyActualModelBadge,{conversationId:agyChild,compact:!0}))'), "subagent tab header", 1
    rpc = next(after[:-len(before)] for before, after, label, _ in models.rules() if label == "generator metadata service")
    target = 'getCascadeTrajectory:async z=>\nn(B=>zna('
    yield target, rename(rpc, dict(g="n", zc="Ec", Yfa="Oga")) + target, "generator metadata service", 1
    tab = 'a.isPreview&&"italic")},v),r&&!q&&t&&H.createElement'
    yield tab, tab.replace(',r&&', ',!p&&a.content.type==="subagentView"&&H.createElement(agyActualModelBadge,{conversationId:a.content.subagentView.childCascadeId,compact:!0}),r&&'), "tab strip", 1


def media_rules():
    shared = {label: (before, after) for before, after, label, count in media.rules()}
    chip, tagged = shared["file chips"]
    yield chip.replace(":N,", ":L,"), rename(tagged, {"N": "L"}), "file chips", 2
    pane = 'var Ike=({cascadeId:a,disableFocusOnBgClick:b,isBestOfNMode:c,errorCard:d})=>{var f='
    yield pane, pane.replace('var f=', 'var agyWorkspace=YX(a),f='), "conversation pane", 1
    yield *shared["conversation workspace"], "conversation workspace", 1
    before, after = shared["artifact card"]
    yield before.replace('x?E:', 'A?G:'), after.replace('x?E:', 'A?G:'), "artifact card", 1
    entry = 'async function Nkb(a,b,c,d="",f)'
    yield entry, media.PANE_HELPERS.replace('w0b(path)', 'w9b(path)') + entry, "media helpers", 1
    yield 'Hb=new Map([["",yb]])', 'Hb=new Map([["",Object.assign(yb,{agyDesktopFileProvider:true})]])', "local provider", 1
    stat = 'let k,l=CC(a.toString(),d),m=zib.test(a.path.split("#")'
    yield stat, stat.replace("let k,", "let k,agyMedia=!d&&agyPaneMedia(a,b,c?.conversationId),"), "media path", 1
    stream = next(after for before, after, *_ in media.rules() if before == 'if(h&&h.size>d)return')
    yield 'if(k&&k.size>d)return', rename(stream, dict(h="k", fI="$I", Tg="Cg")), "media streaming", 1
    yield 'F=(0,H.useMemo)(()=>$I(E),[E]);n=M3(E)', 'F=t?.data?.agyMediaKind??$I(E);n=M3(E)', "media type", 1
    yield 'var xa=gD(ng(a)),qa=sa(await ia(fetch(t.data.blobUrl)))', '''var xa=gD(ng(a));
        if(t.data.agyMediaKind){
          const original=sa(await ia(y.get(m.authority).readFile(CC(a,q),{conversationId:p,userInitiated:true})));
          sa(await ia(M.downloadBlob(new Blob([original]),xa)));return;
        }var qa=sa(await ia(fetch(t.data.blobUrl)))''', "original download", 1
    yield '[t,a,M]),L=n.get("enhancedFileViewer")', '[t,a,M,y,m,p,q]),L=n.get("enhancedFileViewer")', "viewer dependencies", 1
    yield 'la=L&&N==="image"&&!ma&&va', 'agyDesktopImage=!q&&N==="image"&&agyPaneMedia(m,y.get(m.authority),p),la=(L||agyDesktopImage)&&N==="image"&&!ma&&va', "image stage", 1
    yield 'blobUrl:la?v:void 0,textByteSize:la&&u!==null?(new TextEncoder).encode(u).byteLength:null', 'blobUrl:la?v:void 0,defaultPan:agyDesktopImage,textByteSize:t?.data?.agySize??(la&&u!==null?(new TextEncoder).encode(u).byteLength:null)', "image size", 1
    yield 'function pWd(a){var {blobUrl:b,', 'function pWd(a){var agyDefaultPan=a.defaultPan,{blobUrl:b,', "pan setting", 1
    yield '[r,t]=(0,H.useState)("annotate"),[u,v]', '[r,t]=(0,H.useState)(agyDefaultPan?"pan":"annotate"),[u,v]', "pan mode", 1
    yield 'onMouseDownCapture:ja,onClickCapture:ua=>{U.current', 'onMouseDownCapture:ja,onDragStartCapture:ev=>{if(ev.target instanceof HTMLImageElement)ev.preventDefault()},onClickCapture:ua=>{U.current', "native drag", 1
    yield 'var Ga=Ia=>{var bb={x:Da.x+Ia.clientX-ya,', 'var Ga=Ia=>{if(!(Ia.buttons&5)){Ka();return}var bb={x:Da.x+Ia.clientX-ya,', "pan buttons", 1
    yield 'Ka=()=>{window.removeEventListener("mousemove",Ga)', 'Ka=()=>{window.removeEventListener("blur",Ka);window.removeEventListener("mousemove",Ga)', "pan cleanup", 1
    yield 'T.current=Ka;window.addEventListener("mousemove",Ga)', 'T.current=Ka;window.addEventListener("blur",Ka);window.addEventListener("mousemove",Ga)', "pan release", 1
    yield 'var m=uO(b),[n,p]=', 'var agyNativeOpen=B0(),agyInlineUri=agyInlineFile(d),m=uO(b),[n,p]=', "inline media", 1
    image = 'if(D)return H.createElement(CH,{mediaType:"image",\nsrc:m,originalFilePath:d},H.createElement("img",{src:m,alt:c??""'
    yield image, 'var agyOpen=agyInlineUri?ev=>{ev?.stopPropagation();(h||agyNativeOpen)(agyInlineUri)}:void 0;' + image.replace('src:m,alt:', 'src:m,"data-file-uri":agyInlineUri,...(agyOpen?uo(agyOpen):{}),alt:'), "inline image", 1
    for target in ['ref:C,"data-carousel-media-src":F?E:void 0,...I,', 'ref:C,"data-carousel-media-src":F?\nE:void 0,...(f?I:void 0)']:
        yield target, target.replace('ref:C,','ref:C,"data-file-uri":agyInlineUri,').replace('...I,','...(agyOpen?uo(agyOpen):I),').replace('f?I:', 'f?(agyOpen?uo(agyOpen):I):'), "media carousel", 1
    feed = 'function X2c({imageUrl:a,caption:b,title:c,cascadeId:d,compact:f=!1}){var [g,h]'
    yield feed, feed.replace("var [g,h]", "var agyFeedOpen=B0(d),agyFeedUri=agyInlineFile(a),[g,h]"), "feed", 1
    yield '"data-testid":"feed-image-preview-trigger","aria-label":n,onClick:k,', '"data-testid":"feed-image-preview-trigger","data-file-uri":agyFeedUri,"aria-label":n,onClick:agyFeedUri?()=>agyFeedOpen(agyFeedUri):k,', "feed click", 1
    yield 'var d=Kue(a,b,c),f=\nd?.childCascadeId,g=VP(f);', 'var d=Kue(a,b,c),f=d?.childCascadeId,agySubWorkspace=YX(f),g=VP(f);', "subagent root", 1
    target = '"data-testid":"subagent-tab-conversation","data-cascade-id":f,'
    yield target, target + '"data-workspace-root":agySubWorkspace?.toString(),', "subagent workspace", 1


def rules():
    yield from attachment_rules()
    yield from model_rules()
    yield from media_rules()


def transform(src, edits=None):
    for before, after, label, count in rules() if edits is None else edits:
        if src.count(before) != count:
            raise ValueError(f"Missing or ambiguous renderer code: {label}")
        src = src.replace(before, after)
    return src
