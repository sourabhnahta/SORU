import pathlib,sys,unittest,tempfile,zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from build import cef_choice,ubol_choice,safe_zip_extract
from oisd import parse
from patch_cef import replace,patch
class Tests(unittest.TestCase):
    def test_beta_only(self):
        def v(ver,channel):
            return {'cef_version':ver,'channel':channel,'files':[{'name':f'cef_binary_{ver}_windows64'+('_beta' if channel=='beta' else '')+'.tar.bz2','type':'standard'}]}
        self.assertEqual(cef_choice({'windows64':{'versions':[v('150.1.2','beta'),v('150.1.3','beta'),v('151.0.0','stable')]}})[0]['cef_version'],'150.1.3')
        with self.assertRaises(RuntimeError):cef_choice({'windows64':{'versions':[v('151.0.0','stable')]}})
    def test_ubol(self):
        a={'name':'uBOLite_2026.1210.1510.chromium.zip','digest':'sha256:'+'a'*64}
        self.assertEqual(ubol_choice([{'assets':[a]}])[1],a)
        with self.assertRaises(RuntimeError):ubol_choice([{'assets':[{'name':a['name']}]}])
    def test_oisd(self):
        s='\n'.join(f'*.ad{i}.example' for i in range(1000))
        self.assertEqual(len(parse('# comment\n'+s)),1000)
        with self.assertRaises(ValueError):parse(s+'\n||bad.example^')
    def test_patch_guard(self):
        self.assertEqual(replace('abc','b','d'),'adc')
        with self.assertRaises(RuntimeError):replace('abb','b','d')
    def test_theme_patch(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d); sample=root/'tests'/'cefsimple'; sample.mkdir(parents=True)
            (sample/'cefsimple_win.cc').write_text('#include <windows.h>\n  if (!sandbox_info) {\n    settings.no_sandbox = true;\n  }')
            (sample/'simple_app.h').write_text('  void OnContextInitialized() override;')
            (sample/'simple_app.cc').write_text('#include <string>\nSimpleApp::SimpleApp() = default;\n  CEF_REQUIRE_UI_THREAD();\nurl = "https://www.google.com";\nreturn CefSize(800, 600);\ncef_runtime_style_t runtime_style = CEF_RUNTIME_STYLE_DEFAULT;\nconst bool use_views = !command_line->HasSwitch("use-native");')
            patch(root)
            app=(sample/'simple_app.cc').read_text()
            self.assertIn('AppendSwitch("force-dark-mode")',app)
            self.assertIn('soru::AccentColor()',app)
            self.assertIn('CEF_COLOR_VARIANT_DARK, 0',app)
            self.assertIn('CEF_COLOR_VARIANT_TONAL_SPOT, color',app)
            self.assertNotIn('enable-force-dark',app)
            self.assertIn('soru::glass::Prepare()',app)
            self.assertIn('if (!g_glass_prepared)',app)
            self.assertTrue((sample/'soru_glass.h').exists())
            self.assertIn('cef_runtime_style_t runtime_style = CEF_RUNTIME_STYLE_CHROME;', app)
            self.assertIn('const bool use_views = false;', app)
            self.assertNotIn('const bool use_views = !command_line', app)
    def test_glass_manifest(self):
        import re,json
        src=(pathlib.Path(__file__).resolve().parents[1]/'src/soru_glass.h').read_text()
        statement=src.split('out << ',1)[1].split(';',1)[0]
        parts=re.findall(r'R"\((.*?)\)"',statement)
        manifest=json.loads('[24,40,60]'.join(parts))
        self.assertEqual(manifest['name'],'Soru Glass')
        self.assertEqual(manifest['theme']['images']['theme_frame'],'frame.png')
        self.assertEqual(manifest['theme']['images']['theme_toolbar'],'toolbar.png')
        self.assertEqual(manifest['theme']['images']['theme_tab_background'],'tab.png')
        self.assertNotIn('permissions',manifest)
        self.assertNotIn('background',manifest)
        self.assertIn('S O R U',src)
        self.assertIn('AccentColor()',src)
    def test_privacy_and_about(self):
        import json
        root=pathlib.Path(__file__).resolve().parents[1]
        policy=(root/'src/soru_policy.h').read_text()
        self.assertIn('L"AllowDeletingBrowserHistory",1',policy)
        self.assertIn('L"HttpsOnlyMode",L"force_enabled"',policy)
        self.assertIn('L"HttpsUpgradesEnabled",1',policy)
        self.assertIn('"time_to_live_in_hours":2160',policy)
        self.assertNotIn('DiskCacheSize',policy)
        runtime=(root/'src/runtime/runtime.js').read_text()
        self.assertIn('chrome.history.deleteRange',runtime)
        self.assertIn('90 * 24 * 60 * 60 * 1000',runtime)
        self.assertNotIn('fetch(',runtime)
        self.assertNotIn('browsingData.remove',runtime)
        manifest=json.loads((root/'src/runtime/manifest.json').read_text())
        self.assertIn('history',manifest['permissions'])
        self.assertIn('Made by Sourabh Nahta 🪷',(root/'src/runtime/about.html').read_text(encoding='utf-8'))
    def test_newtab_override(self):
        import json
        root=pathlib.Path(__file__).resolve().parents[1]/'src/runtime'
        manifest=json.loads((root/'manifest.json').read_text())
        self.assertEqual(manifest['chrome_url_overrides']['newtab'],'newtab.html')
        self.assertIn('src="newtab.js"',(root/'newtab.html').read_text())
        self.assertIn('window.location.replace("https://search.brave.com/")',(root/'newtab.js').read_text())
    def test_zip_escape(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d)/'bad.zip'
            with zipfile.ZipFile(path,'w') as z:z.writestr('../escape','x')
            with self.assertRaises(RuntimeError):safe_zip_extract(path,pathlib.Path(d)/'out')
if __name__=='__main__':unittest.main()
