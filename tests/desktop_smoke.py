"""Offline smoke test on a built desktop. Requires Playwright, psutil and FFmpeg."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import psutil
from playwright.sync_api import sync_playwright

HUB_ORIGINS = ("http://127.0.0.1:", "https://127.0.0.1:")


def check_chat_media(page, home, ffmpeg):
    """Mount the real chat chip and route its openUri callback to the real reader.

    Only the filesystem provider is a fixture. The large-file branch uses
    the desktop preview bridge, reading the actual padded files on disk.
    """
    results = []
    for ext in ("jpg", "mp4"):
        sample = home / ("small." + ext)
        opts = ["-c:v","libx264","-bsf:v","filter_units=remove_types=6","-pix_fmt","yuv420p"] if ext == "mp4" else []
        subprocess.run([ffmpeg,"-loglevel","error","-f","lavfi","-i","color=s=16x16:d=1",
                        "-frames:v","1",*opts,str(sample)], check=True)
        raw = sample.read_bytes()
        assert len(raw) <= 1024
        for size in (1024, 20*1024*1024, 20*1024*1024+1):
            file = home / f"chat-{size}.{ext}"
            with file.open("wb") as stream:
                stream.write(raw)
                stream.truncate(size)
            page.evaluate("args=>agyQaChip(...args)", [file.as_uri(), size, base64.b64encode(raw).decode(), ext])
            page.get_by_test_id("qa-file-link").click(timeout=5000)
            result = page.evaluate("() => window.agyQaOpened")
            assert result == [16,16,size > 20*1024*1024], (file, result)
            results.append(file.name)
    return results


CHIP_PROBE = """
window.agyQaChip=(uri,size,bytes,ext)=>{
  const node=document.createElement("div");
  node.style.cssText="position:fixed;top:10px;left:10px;z-index:2147483645";
  document.body.append(node);
  const root=(0,$n.createRoot)(node);
  let resolve;
  window.agyQaOpened=new Promise(ok=>resolve=ok);
  const openUri=async value=>{
    try {
      const provider={agyDesktopFileProvider:true,isLocalConversation:()=>true,
        stat:async()=>({size,mtime:1}),readFile:async()=>{
          if(size>20971520)throw Error('unexpected full read');
          const data=new Uint8Array(size);
          data.set(Uint8Array.from(atob(bytes),c=>c.charCodeAt(0)));
          return data;
        }};
      const q=await Rgb(Cg(value),provider,{conversationId:'offline-test'});
      if(q?.data?.kind!=='binary')throw Error('unexpected response '+q?.error);
      const asset=document.createElement(ext==='jpg'?'img':'video');
      const dims=await new Promise((ok,fail)=>{
        const timer=setTimeout(()=>fail(Error('decode timeout')),5000);
        asset.onerror=()=>fail(Error('decode failed'));
        asset.onload=asset.onloadedmetadata=()=>{
          clearTimeout(timer);
          ok([asset.naturalWidth||asset.videoWidth,asset.naturalHeight||asset.videoHeight]);
        };
        asset.src=q.data.blobUrl;
      });
      URL.revokeObjectURL(q.data.blobUrl);
      resolve([...dims,q.data.agySize===size]);
    } catch(err) { resolve(String(err)); }
    finally {root.unmount();node.remove();}
  };
  root.render(F.createElement(CHIP,{fileUri:uri,openUri,iconOverride:null,testId:'qa-file-link'}));
};
"""


def smoke(desktop, menu_image=None):
    executable = desktop/"Antigravity.exe"
    bundle = desktop/"resources/local-ui"
    expected = hashlib.sha256((bundle/"main.js").read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix="agy-desktop-test-", ignore_cleanup_errors=True) as temp:
        home = Path(temp)
        profile = home/"profile"
        fixture = home/"clip #1.mp4"
        png = home/"picture large.png"
        env = os.environ.copy()
        env.update(USERPROFILE=temp, HOME=temp, APPDATA=str(home/"Roaming"),
                   LOCALAPPDATA=str(home/"Local"), ANTIGRAVITY_WSL_DISTRO="",
                   HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9",
                   NO_PROXY="localhost,127.0.0.1")
        for key in ("DEV_URL", "ELECTRON_RUN_AS_NODE", "GOOGLE_APPLICATION_CREDENTIALS"):
            env.pop(key, None)
        for directory in (profile, home/"Roaming", home/"Local"):
            directory.mkdir()
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise RuntimeError("FFmpeg is required for the video fixture")
        subprocess.run([ffmpeg,"-loglevel","error","-f","lavfi","-i","color=s=96x64:d=1",
                        "-c:v","libx264","-pix_fmt","yuv420p",str(fixture)], check=True)
        with fixture.open("ab") as file:
            file.truncate(48*1024*1024)
        subprocess.run([ffmpeg,"-loglevel","error","-f","lavfi","-i","color=s=1024x640",
                        "-frames:v","1",str(png)], check=True)
        with png.open("ab") as file:
            file.truncate(24*1024*1024)
        screenshot = home/"subagent screenshot #1.png"
        subprocess.run([ffmpeg,"-loglevel","error","-f","lavfi","-i","testsrc2=s=2880x1800",
                        "-frames:v","1",str(screenshot)], check=True)
        assert screenshot.stat().st_size < 20*1024*1024
        proc = subprocess.Popen([str(executable), "--user-data-dir="+str(profile),
                "--remote-debugging-address=127.0.0.1","--remote-debugging-port=0","--headless",
                "--proxy-server=http://127.0.0.1:9","--proxy-bypass-list=localhost;127.0.0.1"],
                cwd=home, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            deadline=time.monotonic()+65
            portfile=profile/"DevToolsActivePort"
            while time.monotonic()<deadline and not portfile.exists() and proc.poll() is None:
                time.sleep(.15)
            if not portfile.exists(): raise RuntimeError("Test desktop did not publish its local test port")
            port=portfile.read_text().splitlines()[0]
            local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            while time.monotonic()<deadline:
                try:
                    with local.open("http://127.0.0.1:"+port+"/json/list",timeout=1) as targets:
                        if any(t["url"].startswith(HUB_ORIGINS) for t in json.load(targets)): break
                except OSError:
                    pass
                time.sleep(.15)
            with sync_playwright() as pw:
                browser=pw.chromium.connect_over_cdp("http://127.0.0.1:"+port)
                page=None
                while time.monotonic()<deadline and page is None:
                    for ctx in browser.contexts:
                        for item in ctx.pages:
                            if item.url.startswith(HUB_ORIGINS):
                                page=item
                                break
                    if page is None:
                        # Pump the synchronous Playwright dispatcher during WebContentsView startup.
                        session=browser.new_browser_cdp_session()
                        session.send("Target.getTargets"); session.detach()
                        time.sleep(.15)
                if page is None: raise RuntimeError("The isolated local Hub did not start")
                page.wait_for_function("() => document.querySelector('#root')?.childElementCount && window.electronNative?.fileActions && !!globalThis.agyLocalUI",timeout=30000)
                result=page.evaluate("""async ({movie,img})=>{
                  const bridge=window.electronNative.fileActions;
                  const script=await (await fetch('/main.js')).arrayBuffer();
                  const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',script)),v=>v.toString(16).padStart(2,'0')).join('');
                  const meta=await bridge.inspect(movie,{metadataOnly:true});
                  const pic=await bridge.inspect(img);
                  const source=await bridge.openPreview(movie);
                  const video=document.createElement('video'); video.preload='metadata';
                  const decoded=await new Promise((ok,fail)=>{
                    const timer=setTimeout(()=>fail(Error('media timeout')),12000);
                    video.onloadedmetadata=()=>{clearTimeout(timer);ok([video.videoWidth,video.videoHeight,video.duration])};
                    video.onerror=()=>{clearTimeout(timer);fail(Error('media '+video.error?.code+' '+video.error?.message))};
                    video.src=source.url; document.body.append(video);
                  });
                  video.muted=true;
                  await video.play();
                  await new Promise((ok,fail)=>{
                    const timer=setTimeout(()=>fail(Error('no decoded frame')),8000);
                    video.requestVideoFrameCallback(()=>{clearTimeout(timer);ok()});
                  });
                  video.removeAttribute('src');video.load();video.remove();
                  const big=await bridge.openPreview(img);
                  const thumb=new Image();thumb.src=big.url;await thumb.decode();
                  return {hash,decoded,frameDisplayed:true,movieSize:meta.size,dimensions:[pic.width,pic.height],
                    hoverThumb:Boolean(pic.previewUrl),thumbnailBytes:big.url.length,thumbSize:[thumb.width,thumb.height]};
                }""", {"movie":str(fixture),"img":str(png)})
                assert result["hash"]==expected, "Language server served a different bundle"
                assert result["decoded"]==[96,64,1], result
                assert result["dimensions"]==[1024,640] and result["hoverThumb"],result
                assert 0<result["thumbnailBytes"]<2*1024*1024,result
                # Exercise the actual release's handlers with a local chip on its offline onboarding screen.
                result["icons"] = page.evaluate("""async () => {
                  const base=new URL('/symbols-icons/symbol-icon-theme.json',location.href);
                  const theme=await (await fetch(base)).json();
                  const urls=[...new Set(Object.values(theme.iconDefinitions).map(v=>new URL(v.iconPath,base).href))];
                  for(let i=0;i<urls.length;i+=16) await Promise.all(urls.slice(i,i+16).map(async url=>{
                    const r=await fetch(url);
                    if(!r.ok||!r.headers.get('content-type')?.includes('image/svg+xml')) throw Error(url);
                    const picture=new Image();picture.src=url;await picture.decode();
                    if(!picture.naturalWidth) throw Error(url);
                  }));
                  return urls.length;
                }""")
                assert result["icons"] >= 300
                page.evaluate("""file=>{
                  const chip=document.createElement('button'); chip.id='agy-qa-clip';
                  chip.dataset.fileUri=file; chip.textContent='Local video';
                  chip.style.cssText='position:fixed;left:40px;top:50px;z-index:2147483645';
                  const pane=document.createElement('div');pane.dataset.testid='subagent-tab-conversation';
                  pane.append(chip);document.body.append(pane);
                }""",fixture.as_uri())
                page.locator("#agy-qa-clip").click(button="right")
                icons=page.locator('.agy-file-menu [role="menuitem"] svg[aria-hidden="true"]')
                assert icons.count()==5
                assert icons.evaluate_all("els=>els.every(e=>e.getBoundingClientRect().width===16 && e.firstChild.getTotalLength()>0)")
                result["menuIcons"]=icons.count()
                if menu_image:
                    page.keyboard.press("Escape")
                    page.locator("#agy-qa-clip").evaluate("el=>{el.parentElement.removeAttribute('data-testid');el.parentElement.dataset.workspaceRoot='file:///C:/'}")
                    page.locator("#agy-qa-clip").click(button="right")
                    page.get_by_role("menuitem",name="Copy path",exact=True).hover()
                    page.locator(".agy-file-menu").screenshot(path=menu_image)
                    page.keyboard.press("Escape")
                    page.locator("#agy-qa-clip").evaluate("el=>el.parentElement.dataset.testid='subagent-tab-conversation'")
                    page.locator("#agy-qa-clip").click(button="right")
                result["menuTheme"] = page.evaluate("""() => {
                  const menu=document.querySelector('.agy-file-menu'), reference=document.createElement('div');
                  reference.className='agy-overlay bg-card text-foreground rounded-[10px] border border-border shadow-md';
                  document.body.append(reference);
                  const colors=e=>{const s=getComputedStyle(e);return [s.backgroundColor,s.color,s.borderTopColor,s.borderRadius]};
                  const before=colors(menu);
                  if(before.join()!==colors(reference).join()||before[0]==='rgba(0, 0, 0, 0)')throw Error('Native menu style mismatch');
                  const palette=document.documentElement, old=palette.getAttribute('style');
                  for(const [k,v] of Object.entries({'--card':'#fafafa','--foreground':'#111','--border':'#ccc'}))palette.style.setProperty(k,v);
                  const after=colors(menu);
                  if(after.join()!==colors(reference).join()||after[0]===before[0])throw Error('Menu does not follow theme');
                  if(old===null)palette.removeAttribute('style');else palette.setAttribute('style',old);
                  reference.remove();return [before[0],after[0]];
                }""")
                page.locator(".agy-file-menu").get_by_text("QuickLook",exact=True).click()
                page.wait_for_function("() => document.querySelector('.agy-file-overlay video')?.videoWidth === 96",timeout=12000)
                page.keyboard.press("Escape")
                assert page.locator(".agy-file-overlay").is_hidden()
                assert page.evaluate("document.activeElement.id")== "agy-qa-clip"
                result["overlayAndFocus"]=True
                # Exercise a normal image in QuickLook under Desktop's actual
                # img-src policy. A 384px hover thumbnail is not a full preview.
                chip=page.locator("#agy-qa-clip")
                chip.evaluate("(el, uri) => el.dataset.fileUri=uri", screenshot.as_uri())
                chip.click()
                picture=page.locator(".agy-file-stage img")
                picture.wait_for(timeout=5000)
                dims=picture.evaluate("""async el=>{
                  await el.decode();
                  return [el.naturalWidth,el.naturalHeight,el.src.split(':')[0]];
                }""")
                assert dims==[2880,1800,"blob"], dims
                result["quickLookPng"]=dims
                page.evaluate("""() => {
                    window.releasedUrls=[];
                    const revoke=URL.revokeObjectURL.bind(URL);
                    URL.revokeObjectURL=url=>{releasedUrls.push(url); revoke(url)};
                }""")
                url=picture.get_attribute("src")
                page.keyboard.press("Space")
                assert page.locator(".agy-file-overlay").is_hidden()
                assert page.evaluate("url=>releasedUrls.includes(url)",url)
                assert page.evaluate("document.activeElement.id")=="agy-qa-clip"
                # Exercise the shipped native viewer and its real pan controls in this
                # disposable profile. Only expose lexical functions on the test reload.
                probe = """window.agyQaPane=async function(uri,size){
                  const provider={agyDesktopFileProvider:true,isLocalConversation:()=>true,
                    stat:async()=>({size,mtime:1}),readFile:()=>{throw Error('full file read')}};
                  const q=await Rgb(Cg(uri),provider,{conversationId:'offline-test'});
                  if(q?.data?.agySize!==size)throw Error('missing streamed native media: '+q?.error);
                  const root=document.createElement('div');root.style.cssText='position:fixed;inset:30px;background:var(--card);z-index:9999';
                  document.body.append(root);
                  (0,$n.createRoot)(root).render(F.createElement(VFd,{blobUrl:q.data.blobUrl,textByteSize:size,defaultPan:true},F.createElement('img',{src:q.data.blobUrl,style:{width:200}})));
                };
                window.agyQaModel=function(){
                  const step={step:{case:'plannerResponse'},metadata:{generatorModel:1535}};
                  const child={trajectorySlice:{stepsInSlice:[step],stepsSlice:Sd,totalStepsLength:1,totalGeneratorMetadataLength:1}};
                  const provider={getState:()=>child,onDidChange:()=>({dispose(){}})};
                  const generators={listen:()=>()=>{},peek:()=>provider};
                  const status={trajectorySummaries:{summaries:{}}};
                  const redux={store:{getState:()=>status},subscription:{addNestedSub:()=>()=>{}}};
                  const service=pHb({async getCascadeTrajectoryGeneratorMetadata(request){
                    if(request.generatorMetadataOffset!==0||request.cascadeId!=='fixture')throw Error('wrong request');
                    return {generatorMetadata:[zc(L.CortexStepGeneratorMetadataSchema,{stepIndices:[0],metadata:{case:'chatModel',
                      value:{model:1535,responseModelFull:'gemini-4-neon',modelDisplayName:'Gemini 4 Neon (XHigh)'}}})]};
                  }},{disableLocalFocusTracking:true});
                  const host=document.createElement('div');host.id='agy-qa-badge';document.body.append(host);
                  (0,$n.createRoot)(host).render(F.createElement(nm.Provider,{value:redux},F.createElement($H.Provider,{value:generators},
                    F.createElement(Nz.Provider,{value:service},F.createElement(agyActualModelBadge,{conversationId:'fixture'})))));
                };"""
                anchor = "function tId({conversationId:"
                shipped_js = (bundle/"main.js").read_bytes().decode("utf-8")
                if "function MQd({conversationId:" in shipped_js:
                    anchor = "function MQd({conversationId:"
                    for key, value in [("Rgb(Cg(", "Wjb(sg("), ("$n.createRoot", "hn.createRoot"),
                                       ("F.createElement", "H.createElement"), ("VFd,", "jOd,"),
                                       ("stepsSlice:Sd", "stepsSlice:Qd"), ("pHb(", "MLb("),
                                       ("zc(L.", "Ac(O."), ("nm.Provider", "rl.Provider"),
                                       ("$H.Provider", "KH.Provider"), ("Nz.Provider", "Yy.Provider")]:
                        probe = probe.replace(key, value)
                elif "function RJe({conversationId:" in shipped_js:
                    anchor = "function RJe({conversationId:"
                    for key, value in [("Rgb(Cg(", "Nkb(ng("), ("$n.createRoot", "vn.createRoot"),
                                       ("F.createElement", "H.createElement"), ("VFd,", "pWd,"),
                                       ("stepsSlice:Sd", "stepsSlice:Qd"), ("pHb(", "XNb("),
                                       ("zc(L.", "Ec(O."), ("nm.Provider", "Bl.Provider"),
                                       ("$H.Provider", "UI.Provider"), ("Nz.Provider", "Iz.Provider")]:
                        probe = probe.replace(key, value)
                elif "function SPd({conversationId:" in shipped_js or "function UPd({conversationId:" in shipped_js:
                    newer = "function UPd({conversationId:" in shipped_js
                    anchor = "function UPd({conversationId:" if newer else "function SPd({conversationId:"
                    probe += CHIP_PROBE.replace("CHIP", "DLb" if newer else "ALb")
                    for key, value in [("Rgb(Cg(", "Fmb(ng(" if newer else "Cmb(ng("),
                                       ("$n.createRoot", "Cn.createRoot" if newer else "Dn.createRoot"),
                                       ("F.createElement", "I.createElement"), ("VFd,", "gnd," if newer else "end,"),
                                       ("pHb(", "LQb(" if newer else "IQb("), ("zc(L.", "Bc(N." if newer else "Cc(N."),
                                       ("nm.Provider", "Hl.Provider" if newer else "Il.Provider"),
                                       ("$H.Provider", "xJ.Provider" if newer else "yJ.Provider"),
                                       ("Nz.Provider", "dA.Provider" if newer else "eA.Provider")]:
                        probe = probe.replace(key, value)
                assert shipped_js.count(anchor) == 1
                page.route("**/main.js*", lambda route: route.fulfill(content_type="text/javascript", body=shipped_js.replace(anchor,probe+anchor)))
                page.reload()
                page.wait_for_function("() => typeof window.agyQaPane === 'function'")
                if page.evaluate("() => typeof window.agyQaChip === 'function'"):
                    result["chatMedia"] = check_chat_media(page, home, ffmpeg)
                page.evaluate("([uri,size])=>agyQaPane(uri,size)",[png.as_uri(),png.stat().st_size])
                assert page.get_by_test_id("media-mode-pan").get_attribute("aria-pressed")=="true"
                layer = page.get_by_test_id("media-transform-layer")
                image = layer.locator("img")
                image.evaluate("el=>el.decode()")
                box = image.bounding_box()
                x,y=box["x"]+50,box["y"]+30
                page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+42,y+20,steps=6);page.mouse.up()
                first=layer.evaluate("el=>el.style.transform")
                page.mouse.move(x+52,y+40)
                assert "translate(42px, 20px)" in first and layer.evaluate("el=>el.style.transform")==first,first
                result["nativePanePan"]=True
                page.evaluate("agyQaModel()")
                badge=page.locator("#agy-qa-badge").get_by_test_id("subagent-actual-model-badge")
                badge.wait_for(timeout=8000)
                result["actualModelBadge"]=badge.inner_text()
                assert result["actualModelBadge"]=="Gemini 4 Neon (XHigh)"
                print(json.dumps(result))
                browser.close()
        finally:
            if proc.poll() is None:
                try:
                    children=psutil.Process(proc.pid).children(recursive=True)
                    for child in reversed(children):
                        try: child.terminate()
                        except psutil.NoSuchProcess: pass
                except psutil.NoSuchProcess: pass
                proc.terminate()
                proc.wait(timeout=10)


if __name__=="__main__":
    smoke(Path(sys.argv[1]).resolve(),sys.argv[2] if len(sys.argv)>2 else None)
