"""Browser-level checks for local file UI event handling."""
from pathlib import Path
import os
import unittest

from playwright.sync_api import sync_playwright


RUNTIME = Path(__file__).parents[1] / "media_runtime.js"
PIXEL = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw=="
def launch(browser_type):
    binary = os.environ.get("AGY_TEST_BROWSER")
    chrome = Path(os.environ.get("ProgramFiles", ".")) / "Google/Chrome/Application/chrome.exe"
    if not binary and chrome.is_file():
        binary = str(chrome)
    return browser_type.launch(**({"executable_path": binary} if binary else {}))


def page_with_runtime(browser):
    page = browser.new_page()
    bridge = """
        window.calls=[]; window.openCalls=[];
        window.open=(...args)=>{window.openCalls.push(args); return {closed:false, location:{href:''}}};
        window.electronNative={fileActions:{
          inspect:async path=>({path,name:path.split(/[\\/]/).pop(),size:42,kind:path.endsWith('.mp4')?'video':'image',width:1,height:1,previewUrl:'%s'}),
          openPreview:async path=>({url:path.endsWith('.mp4')?'data:video/mp4;base64,':'%s'}),
          open:async path=>window.calls.push(['open',path]), reveal:async path=>window.calls.push(['reveal',path]),
          copyPath:async (...args)=>window.calls.push(['copy',...args])
        }};
        """ % (PIXEL, PIXEL)
    page.set_content("""
      <div data-testid='subagent-tab-conversation' data-cascade-id='one' data-workspace-root='file:///C:/'><button id='one-a' data-file-uri='file:///C:/one-a.png'>one-a</button><button id='one-b' data-file-uri='file:///C:/one-b.png'>one-b</button>
      <button id='movie' data-file-uri='file:///C:/movie.mp4'>movie</button></div>
      <div data-testid='subagent-tab-conversation' data-cascade-id='two'><button id='two-a' data-file-uri='file:///C:/two-a.png'>two-a</button></div>
      <div data-quotable-pane-cascade-id='main'><button id='main' data-file-uri='file:///C:/main.png'>main</button></div>
    """)
    page.evaluate(bridge)
    page.add_script_tag(path=str(RUNTIME))
    return page


def window_released(page):
    return page.locator(".agy-file-stage[data-panning]").count() == 0


class FileUiTests(unittest.TestCase):
    def test_quicklook_fallback_and_stale_blob_cleanup(self):
        with sync_playwright() as p:
            browser = launch(p.chromium)
            page = page_with_runtime(browser)
            page.evaluate("""() => {
              const api = window.electronNative.fileActions;
              window.released=[];
              const revoke = URL.revokeObjectURL.bind(URL);
              URL.revokeObjectURL = url=>{released.push(url);revoke(url)};
              api.openPreview=async()=>({url:URL.createObjectURL(new Blob(['bad image']))});
            }""")
            page.click("#one-a")
            picture = page.locator(".agy-file-stage img")
            page.wait_for_function("() => document.querySelector('.agy-file-stage img')?.naturalWidth === 1")
            assert picture.get_attribute("src") == PIXEL
            assert page.evaluate("released.length") == 1
            page.evaluate("""() => {
              const api = window.electronNative.fileActions;
              api.openPreview=()=>new Promise(resolve=>window.finish=()=>resolve({url:URL.createObjectURL(new Blob())}));
            }""")
            page.keyboard.press("ArrowRight")
            page.wait_for_function("() => !!window.finish")
            page.keyboard.press("Escape")
            page.evaluate("finish()")
            page.wait_for_function("() => released.length === 2")
            assert picture.count() == 0
            assert page.locator(".agy-file-overlay").is_hidden()
            page.evaluate("""() => {
              const api = window.electronNative.fileActions;
              api.openPreview=async()=>({url:'data:image/png;base64,AA=='});
              api.inspect=async()=>({kind:'image',previewUrl:'data:image/png;base64,AQ=='});
            }""")
            page.click("#one-a")
            page.locator(".agy-file-stage").get_by_text("Could not load this image",exact=False).wait_for(timeout=3000)
            assert picture.count() == 0
            browser.close()

    def test_main_keeps_native_click_and_subagent_drag_releases(self):
        with sync_playwright() as p:
            browser = launch(p.chromium)
            page = page_with_runtime(browser)
            page.eval_on_selector("#main", "el => el.onclick = () => window.clicks = (window.clicks || 0) + 1")
            page.hover("#main")
            page.wait_for_timeout(240)
            assert page.locator(".agy-file-popover").count() == 0
            page.click("#main")
            page.click("#main", button="right")
            page.get_by_text("Open in side panel",exact=True).click()
            assert page.evaluate("window.clicks") == 2 and page.locator(".agy-file-overlay").is_hidden()
            page.click("#one-a")
            picture = page.locator(".agy-file-stage img")
            picture.evaluate("""el => {el.style.width='180px';el.style.height='120px';
                             window.nativeDrag=0;el.ondragstart=()=>window.nativeDrag++}""")
            box = picture.bounding_box()
            x, y = box["x"]+60, box["y"]+40
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x+55,y+25,steps=6)
            assert "translate(55px, 25px)" in picture.evaluate("el=>el.style.transform")
            page.mouse.up()
            page.mouse.move(x+95,y+55)
            assert window_released(page) and page.evaluate("window.nativeDrag") == 0
            assert "translate(55px, 25px)" in picture.evaluate("el=>el.style.transform")
            page.mouse.down()
            page.evaluate("window.dispatchEvent(new Event('blur'))")
            assert window_released(page)
            page.mouse.up()
            browser.close()

    def test_click_is_captured_gallery_stays_in_subagent_and_focus_returns(self):
        with sync_playwright() as p:
            browser = launch(p.chromium)
            page = page_with_runtime(browser)
            page.eval_on_selector("#one-a", "node => node.addEventListener('click', event => { window.nativeClick = true; window.nativeModifiers = [event.ctrlKey,event.metaKey] })")
            page.click("#one-a")
            assert page.locator(".agy-file-overlay").is_visible()
            assert not page.evaluate("window.nativeClick === true")
            page.locator(".agy-file-next").click()
            assert "one-b.png" in page.locator(".agy-file-toolbar span").inner_text()
            assert page.evaluate("document.activeElement.closest(\".agy-file-overlay\") !== null")
            page.keyboard.press("Escape")
            assert page.locator(".agy-file-overlay").is_hidden()
            assert page.evaluate("document.activeElement.id") == "one-a"
            browser.close()


    def test_ctrl_click_preserves_native_action_hover_has_thumbnail_and_video_space_stays_open(self):
        with sync_playwright() as p:
            browser = launch(p.chromium)
            page = page_with_runtime(browser)
            page.eval_on_selector("#one-a", "node => node.addEventListener('click', event => { window.nativeClick = true; window.nativeModifiers = [event.ctrlKey,event.metaKey] })")
            page.click("#one-a", modifiers=["Control"])
            assert page.evaluate("window.nativeClick === true")
            page.hover("#one-a")
            page.wait_for_timeout(220)
            assert page.locator(".agy-file-popover img").count() == 1
            page.click("#movie")
            page.keyboard.press("Space")
            assert page.locator(".agy-file-overlay").is_visible()
            page.keyboard.press("Escape")
            page.evaluate("window.nativeClick = false")
            page.click("#one-a")
            page.locator('[data-action="tab"]').click()
            assert page.evaluate("window.nativeClick")
            assert page.evaluate("window.nativeModifiers[0] || window.nativeModifiers[1]")
            assert page.evaluate("window.openCalls.length") == 0
            browser.close()


    def test_relative_path_uses_the_pane_workspace_and_no_root_disables_it(self):
        with sync_playwright() as p:
            browser = launch(p.chromium)
            page = page_with_runtime(browser)
            page.click("#one-a", button="right")
            page.get_by_text("Copy relative path", exact=True).click()
            assert page.evaluate("window.calls.at(-1)") == ["copy", "C:/one-a.png", True, "file:///C:/" ]
            page.click("#two-a", button="right")
            assert page.get_by_text("Copy relative path", exact=True).is_disabled()
            browser.close()
