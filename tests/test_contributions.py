import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from contributions import compile_registry


class RegistryTest(unittest.TestCase):
    def compile(self, manifest):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"plugin.json"
            path.write_text(json.dumps(manifest),encoding="utf-8")
            return compile_registry([path])

    def test_scoped_panel_command_and_declarative_points(self):
        manifest = {"id":"studio","origin":"plugin://studio-1","contributes":{
            "contextMenus":[{"id":"inspect","title":"Сведения","match":"*.blend","command":"inspect"}],
            "subagentBadges":[{"id":"model","title":"Gemini","match":"google/*"}],
            "dropHandlers":[{"id":"drop","title":"Reference","match":"*.mp4","action":"reference"}],
            "previewProviders":[{"id":"preview","title":"Movie","match":"*.mp4","action":"video"}],
            "hoverProviders":[{"id":"hover","title":"Размер","match":"*.mp4","action":"metadata"}],
        }}
        runtime = self.compile(manifest)
        harness = r"""
          const assert=require('node:assert/strict');
          global.window=global; window.top=window;
          let message, target;
          global.electronNative={fileActions:{inspect:async path=>({path})}};
          Object.defineProperty(global,'navigator',{value:{userActivation:{isActive:true}},configurable:true});
          global.document={querySelectorAll:()=>[
            {src:'https://example.com/',contentWindow:{postMessage(){throw Error('wrong panel')}}},
            {src:'plugin://studio-1/page',contentWindow:{postMessage(m,o){message=m;target=o}}}
          ]};
        """
        checks = r"""
          (async()=>{
            const api=global.agyLocalUI;
            const file='C:\\work\\особая сцена.blend';
            const [item]=api.items('contextMenus',file);
            assert.equal(api.items('contextMenus','abc.blend.exe').length,0);
            assert.equal(api.items('subagentBadges','google/gemini').length,1);
            for(const point of ['dropHandlers','hoverProviders','previewProviders'])
              assert.equal(api.items(point,'film.MP4').length,1);
            await api.invoke(item,file);
            assert.equal(target,'plugin://studio-1');
            assert.deepEqual(message.arguments,{path:file});
            assert.equal(message.command,'inspect');
            await assert.rejects(api.invoke({...item},file));
            navigator.userActivation.isActive=false;
            await assert.rejects(api.invoke(item,file));
          })().catch(e=>{console.error(e);process.exitCode=1;});
        """
        result = subprocess.run(["node","-"],input=harness+runtime+checks,
                                capture_output=True,text=True,encoding="utf-8")
        self.assertEqual(result.returncode,0,result.stderr)

    def test_rejects_external_origin_and_arbitrary_host_action(self):
        with self.assertRaises(ValueError):
            self.compile({"id":"plugin","origin":"https://example.com","contributes":{}})
        with self.assertRaises(ValueError):
            self.compile({"id":"plugin","contributes":{
                "dropHandlers":[{"id":"drop","title":"test","action":"execute"}]}})
