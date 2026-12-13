import os,pathlib,tempfile,sys,unittest,json
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'scripts'))
import build,preflight
class Automation(unittest.TestCase):
    def test_fingerprint_changes_only_on_meaningful_inputs(self):
        v={'cef_version':'158.0.3','chromium_version':'158.0.8127.18','channel':'beta'}; f={'name':'cef_binary_158.0.3_windows64_beta.tar.bz2','sha1':'a'*40}
        r={'tag_name':'1'}; a={'digest':'sha256:'+'b'*64}
        with tempfile.TemporaryDirectory() as temp, patch.object(build,'WORK',pathlib.Path(temp)/'work'), patch.object(build,'DIST',pathlib.Path(temp)/'dist'), patch.object(build,'get_json'), patch.object(build,'cef_choice',return_value=(v,f)),patch.object(build,'ubol_choice',return_value=(r,a)):
            def generate(path):
                path.mkdir(exist_ok=True); (path/'rules.json').write_text('[]'); return {'sha256':os.environ.get('RAW','a')}
            with patch('oisd.generate',side_effect=generate),patch.dict(os.environ,{'GITHUB_SHA':'abc','GITHUB_REPOSITORY':'','SORU_AUTO_RELEASE':'false','SORU_ATTEST':'false','RAW':'1'}):
                first=build.plan_inputs()['fingerprint'];os.environ['RAW']='2'
                self.assertEqual(first,build.plan_inputs()['fingerprint'])
                os.environ['SORU_AUTO_RELEASE']='true'
                self.assertNotEqual(first,build.plan_inputs()['fingerprint'])
    def test_redirect_drops_bearer(self):
        import urllib.request
        req=urllib.request.Request('https://api.github.com/test',headers={'Authorization':'Bearer test'})
        new=build.SafeRedirect().redirect_request(req,None,302,'',{},'https://example.com/asset')
        self.assertFalse(new.has_header('Authorization'))
    def test_no_failed_state_skip(self):
        with patch.object(preflight,'get_json',side_effect=[{'artifacts':[{'workflow_run':{'id':1}}]},{'conclusion':'failure'}]):
            self.assertFalse(preflight.prior_match('owner/repo','x'))
if __name__=='__main__':unittest.main()
