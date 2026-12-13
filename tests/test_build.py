import pathlib,sys,unittest,tempfile,zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
from build import cef_choice,ubol_choice,safe_zip_extract
from oisd import parse
from patch_cef import replace,patch
class Tests(unittest.TestCase):
    @staticmethod
    def version(cef,chrome,channel,kind='standard'):
        full=f'{cef}+g123abc+chromium-{chrome}'
        return {'cef_version':full,'chromium_version':chrome,'channel':channel,'files':[{'name':f'cef_binary_{full}_windows64'+('_beta' if channel=='beta' else '')+'.tar.bz2','type':kind,'sha1':'a'*40}]}
    def test_latest_across_channels(self):
        v=self.version
        def choose(*versions): return cef_choice({'windows64':{'versions':versions}})[0]
        old=v('158.0.3','158.0.8127.18','beta')
        stable=v('158.0.6','158.0.8127.89','stable')
        beta=v('160.0.1','160.0.8200.1','beta')
        self.assertEqual(choose(old,stable)['chromium_version'],'158.0.8127.89')
        self.assertEqual(choose(stable,beta)['channel'],'beta')
        self.assertEqual(choose(stable)['channel'],'stable')
        self.assertEqual(choose(beta)['channel'],'beta')
        self.assertEqual(choose(v('158.0.7','158.0.8127.9','beta'),stable)['channel'],'stable')
        self.assertEqual(choose(v('158.0.6','158.0.8127.89','beta'),stable)['channel'],'stable')
        self.assertEqual(choose(stable,v('160.0.1','160.0.8200.1','dev'))['channel'],'stable')
        self.assertEqual(choose(stable,v('160.0.1','160.0.8200.1','beta','minimal'))['channel'],'stable')
        with self.assertRaises(RuntimeError): choose(v('160.0.1','160.0.8200.1','dev'))
    def test_downgrade_guard(self):
        from build import ensure_not_older,guard_published_version
        from unittest.mock import patch
        ensure_not_older('158.0.8127.89','158.0.8127.18')
        ensure_not_older('158.0.8127.89','158.0.8127.89')
        with self.assertRaises(RuntimeError): ensure_not_older('158.0.8127.9','158.0.8127.89')
        rel={'tag_name':'soru-beta-12','assets':[{'name':'build-info.json','browser_download_url':'https://github.com/owner/repo/releases/download/soru-beta-12/build-info.json'}]}
        with patch('build.get_json',side_effect=[[rel],{'chromium':'160.0.8200.1'}]):
            with self.assertRaises(RuntimeError): guard_published_version('158.0.8127.89','owner/repo')
        with patch('build.get_json',return_value=[]): guard_published_version('158.0.8127.89','owner/repo')
    def test_client_downgrade_guard_present(self):
        s=(pathlib.Path(__file__).resolve().parents[1]/'scripts/update.ps1').read_text()
        self.assertIn('[version]$next.chromium -lt [version]$current.chromium',s)
        self.assertLess(s.index('Chromium downgrade rejected'),s.index('# Test candidate'))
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
