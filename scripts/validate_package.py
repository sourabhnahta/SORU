"""Offline package checks: structural integrity, not proof of live browser privacy."""
import json,pathlib,zipfile,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1]; DIST=ROOT/'dist'
def validate():
    with zipfile.ZipFile(DIST/'Soru-Browser-Windows-x64.zip') as z:
        required=['Soru Browser.exe','Soru Settings.exe','update.ps1','payload/cefsimple.exe','payload/cefsimple.dll','payload/libcef.dll','payload/build-info.json','payload/extensions/ubol/manifest.json','payload/extensions/oisd/manifest.json','payload/extensions/runtime/manifest.json']
        names=z.namelist()
        if len(set(n.lower() for n in names))!=len(names): raise RuntimeError('Duplicate ZIP paths')
        for n in required:
            if n not in names or z.getinfo(n).file_size==0: raise RuntimeError('Missing '+n)
        if z.testzip() is not None: raise RuntimeError('ZIP corruption')
        for n in ('ubol','oisd','runtime'):
            m=json.loads(z.read(f'payload/extensions/{n}/manifest.json'))
            if m.get('manifest_version')!=3: raise RuntimeError('Unexpected manifest version')
        rules=z.read('payload/extensions/oisd/rules.json')
        if hashlib.sha256(rules).hexdigest()!=json.loads((ROOT/'work/plan.json').read_text())['inputs']['oisd_rules_sha256']: raise RuntimeError('OISD rules changed after planning')
        if json.loads(z.read('payload/build-info.json'))!=json.loads((DIST/'build-info.json').read_text()): raise RuntimeError('Build metadata mismatch')
    print('Package structure, ZIP CRC, manifests and OISD digest passed.')
if __name__=='__main__': validate()
