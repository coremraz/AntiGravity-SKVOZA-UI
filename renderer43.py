"""Desktop 2.43 layouts. Select by unique UI code, irrespective of app version."""
from functools import partial

import renderer42
from renderer42 import rename


def bindings(patch):
    # 2.43.0 and .1 share the same components. Keep the two sets of bundled
    # names together, and scope short viewer variables to their own edits.
    def pick(first, second):
        return (first, second)[patch]

    files = pick(
        dict(n2b="f5b", Zx="uy", ay="wy", jy="Fy", s3a="f5a", m2b="e5b",
             e3a="S4a", J2a="w4a", bD="BD", Sf="Of", **{"$x": "vy"}),
        dict(n2b="i5b", Zx="ty", ay="vy", jy="Ey", s3a="i5a", m2b="h5b",
             e3a="V4a", J2a="z4a", bD="AD", Sf="Of", **{"$x": "uy"}))
    models = dict(H="I", Sd="Ud", Li="Ni", zna="Lna", Oga="Qga", **pick(
        dict(RJe="SPd", WI="zJ", UI="yJ", Gl="Nl", Efb="shb", Fl="Ml", rgc="Kfd",
             Iz="eA", Ec="Cc", KZd="csd", Pue="wEe", Kue="rEe"),
        dict(RJe="UPd", WI="yJ", UI="xJ", Gl="Ml", Efb="vhb", Fl="Ll", rgc="Mfd",
             Iz="dA", Ec="Bc", KZd="esd", Pue="yEe", Kue="tEe")))
    media = dict(H="I", YX="PZ", B0="t0", Cg="Ag", M3="Y_", Kue=models["Kue"], VP="K_",
                 **pick(
        dict(Ike="Hve", Nkb="Cmb", w9b="Dbc", yb="Kb", CC="aD", zib="pkb",
             pWd="end", uo="ip", eP="fP", HI="II", X2c="sme", **{"$I": "EJ"}),
        dict(Ike="Jve", Nkb="Fmb", w9b="Gbc", Hb="ec", yb="fc", CC="$C", zib="skb",
             pWd="gnd", uo="hp", X2c="ume", **{"$I": "DJ"})))
    viewer = {
        "original download": dict(xa="ra", gD=pick("GD", "FD"), qa=pick("da", "ea"),
                                  sa="Ba", ia=pick("oa", "na")),
        "image stage": dict(la=pick("ua", "va"), N="O", ma="ka", va=pick("va", "sa")),
        "image size": dict(la=pick("ua", "va")),
        "native drag": dict(ja="ha", ua=pick("sa", "ta")),
        "pan buttons": dict(Ga="Ea", Ia="Ha", bb=pick("Za", "Ta"), Da="ya", ya="Aa", Ka="Ra"),
        "pan cleanup": dict(Ka="Ra", Ga="Ea"),
        "pan release": dict(Ka="Ra", Ga="Ea"),
    }
    return files, models, media, viewer


def attachment_rules(patch):
    files = bindings(patch)[0]
    for before, after, label, count in renderer42.attachment_rules():
        yield rename(before, files), rename(after, files), label, count


def model_rules(patch):
    models = bindings(patch)[1]
    for before, after, label, count in renderer42.model_rules():
        yield rename(before, models), rename(after, models), label, count


def inline_rules():
    # The source may now be a fallback URL. Route only the original local
    # file to the native tab and keep the shipped referrer policy and errors.
    start = 'var p=eP(d?void 0:b);p=d?b:p??b;'
    yield start, 'var agyNativeOpen=t0(),agyInlineUri=agyInlineFile(g);' + start, "inline media"
    image = 'if(M)return I.createElement(HI,{mediaType:"image",src:x,originalFilePath:g,referrerPolicy:d},I.createElement("img",{src:x,alt:f??""'
    open_file = 'var agyOpen=agyInlineUri?ev=>{ev?.stopPropagation();(l||agyNativeOpen)(agyInlineUri)}:void 0;'
    yield image, open_file + image.replace('src:x,alt:', 'src:x,"data-file-uri":agyInlineUri,...(agyOpen?uo(agyOpen):{}),alt:'), "inline image"
    for attrs in ("...P,", "...(h?P:void 0)"):
        target = 'ref:F,"data-carousel-media-src":L?K:void 0,' + attrs
        yield target, target.replace('ref:F,', 'ref:F,"data-file-uri":agyInlineUri,').replace(attrs, attrs.replace("P", "(agyOpen?uo(agyOpen):P)")), "media carousel"


def media_rules(patch):
    media, viewer = bindings(patch)[2:]
    for before, after, label, count in renderer42.media_rules():
        if label in ("inline media", "inline image", "media carousel"):
            continue
        if label == "artifact card":
            before, after = (s.replace("ref:A?G:", "ref:y?F:") for s in (before, after))
        if label == "subagent root":
            before = before.replace("\n", "")
        names = {**media, **viewer.get(label, {})}
        yield rename(before, names), rename(after, names), label, count
    for before, after, label in inline_rules():
        yield rename(before, media), rename(after, media), label, 1


def rules(patch):
    yield from attachment_rules(patch)
    yield from model_rules(patch)
    yield from media_rules(patch)


def profile(patch):
    files, models, media, _ = bindings(patch)
    deps = {}
    for label, names in (("file references", files), ("model badges", models), ("media viewer", media)):
        deps[label] = [rename(dep.replace("WI=\na=>", "WI=a=>"), names)
                       for dep in renderer42.DEPENDENCIES[label]]
    deps["media viewer"].append('originalFilePath:g,popout:h=!0,className:k="",openUri:l,width:m,height:n')
    return rename(renderer42.MARK, models), deps, partial(rules, patch)


PROFILES = (profile(0), profile(1))
