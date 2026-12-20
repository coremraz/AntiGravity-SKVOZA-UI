"""Desktop 2.41.3 uses the newer agent cards and the earlier image viewer."""
import attachments
import media
import renderer42
from renderer42 import rename


MARK = 'function MQd({conversationId:a,title:b,subtitle:c,loading:d,canceled:f})'
DEPENDENCIES = {
    "file references": ["function Cx(a){return window.electronNative?.getPathForFile",
                        'function qC(a){var b="";', "function y2a(a,b){a=a.slice",
                        'var c2a=["video/webm"', "Tf(I.ContextScopeItemSchema,String("],
    "model badges": ["I.Model[I.Model.UNSPECIFIED]", "function Sd(a,b){if(!a)return{startIndex:",
                     "MH=a=>{var b=(0,H.useContext)(KH)", "Pi=a=>a;", "var Mi={getState:",
                     "var wl=(a,b,...c)=>{var d=b.selector", "Oeb=a=>a.userStatus?.cascadeModelConfigData",
                     "getCascadeTrajectoryGeneratorMetadata(Ac(Dga,", "Occ=a=>vl(b=>",
                     'useContext)(Yy);if(!a)throw Error("useAgentServiceContext'],
    "media viewer": ["var qZ=(...a)=>", "var s_=a=>", 'function bo(a){return{role:"button"',
                     "function P5b(a){var b=a.trim()", "function QH(a){a=a.toLowerCase();",
                     "Fg.extname(", "isLocalConversation=", "function RB(a,b)",
                     "r=Q2(a,{uriPrefix:p||void 0})", "x=(0,H.useContext)(xn)"],
}


def attachment_rules():
    names = dict(BYb="ZZb", gy="rx", iy="tx", hy="sx", qy="Cx", a0a="M2a", AYb="YZb",
                 V_a="y2a", I_a="c2a", IC="qC", Vf="Tf", H="I")
    for before, after, label, count in attachments.rules():
        if label == "composer drop partition":
            names = dict(names, q="r", u="x", y="z")
        yield rename(before, names), rename(after, names), label, count


def model_rules():
    # Keep substitutions local to each component. A short name can mean
    # something different in an adjacent function.
    mapping = {
        "model badge runtime insertion": dict(RJe="MQd", J="I", WI="MH", Gl="wl", Ii="Mi",
                                              Li="Pi", rgc="Occ", Iz="Yy", Fl="vl", Efb="Oeb"),
        "coordinator subagent card": dict(z="A"),
        "regular subagent": dict(B="C", KZd="gBd"),
        "subagent id": dict(Pue="Vme", Kue="Qme", rgc="Occ"),
        "subagent tab header": {},
        "generator metadata service": dict(n="g", z="v", B="x", zna="lna", Ec="Ac", Oga="Dga"),
        "tab strip": {},
    }
    for before, after, label, count in renderer42.model_rules():
        names = mapping[label]
        if label == "generator metadata service":
            before, after = (s.replace("async z=>\nn(", "async z=>n(") for s in (before, after))
        yield rename(before, names), rename(after, names), label, count


def media_rules():
    # The code on either side of the viewer follows the newer layout.
    mapping = {
        "file chips": dict(L="M"),
        "conversation pane": dict(Ike="bfe", YX="qZ"),
        "conversation workspace": {},
        "media helpers": dict(Nkb="Wjb", w9b="P5b"),
        "local provider": dict(Hb="gb", yb="Pa"),
        "media path": dict(CC="RB", zib="Ihb"),
        "media streaming": {"$I": "QH", "Cg": "Fg"},
        "feed": dict(X2c="U7d", B0="s_"),
        "feed click": {},
        "subagent root": dict(Kue="Qme", YX="qZ", VP="pO"),
        "subagent workspace": {},
    }
    for before, after, label, count in renderer42.media_rules():
        if label == "artifact card":
            # Only the ref changed. A also appears in the drive-letter regexp.
            yield before.replace("ref:A?", "ref:y?"), after.replace("ref:A?", "ref:y?"), label, count
        elif label in mapping:
            names = mapping[label]
            yield rename(before, names), rename(after, names), label, count

    # Use the original viewer's download and pan logic with this build's
    # closure variables. In particular J is the download service, K a flag.
    viewer = [
        ("E=(0,F.useMemo)", dict(F="H", fI="QH", Z1="C2"), "media type"),
        ("var sa=NC(", dict(sa="oa", NC="vC", Cg="sg", ta="ra", oa="ta", ia="da",
                           iC="RB", K="J"), "original download"),
        ("[r,a,K])", dict(K="J", M="K"), "viewer dependencies"),
        ('ea=M&&N==="image"', dict(ea="la", M="K", N="M", fa="na"), "image stage"),
        ("blobUrl:v,textByteSize:", dict(v="u"), "image size"),
        ("function VFd(", dict(VFd="jOd"), "pan setting"),
        ("[k,l]=(0,F.useState)", dict(F="H"), "pan mode"),
        ("onMouseDownCapture:I", dict(I="F", P="U"), "native drag"),
        ("var W=V=>", dict(W="ea", V="pa", T="ba", R="X", S="W", Z="aa"), "pan buttons"),
        ("D.current=Z;", dict(Z="aa", W="ea"), "pan release"),
        ("var m=pN(", dict(pN="SM", UZ="s_"), "inline media"),
        ("if(z)return F.createElement", {"F": "H", "TG": "BG", "$o": "bo"}, "inline image"),
        ('ref:u,"data-carousel-media-src"', {"u": "v", "B": "A", "A": "B", "$o": "bo"}, "media carousel"),
    ]
    base = list(media.rules())
    for prefix, names, label in viewer:
        (before, after, _, count), = [rule for rule in base if rule[0].startswith(prefix)]
        if label == "image stage":
            before = before.replace("ea=M", "ea=\nM")
        elif label == "image size":
            before = before.replace("\n", "")
        yield rename(before, names), rename(after, names), label, count


def rules():
    yield from attachment_rules()
    yield from model_rules()
    yield from media_rules()
