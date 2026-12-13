"""Fetch official CEF beta and uBOL assets, build upstream sample with Soru patch."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tarfile, urllib.request, urllib.parse, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
WORK=ROOT/'work'; DIST=ROOT/'dist'
BASE='https://cef-builds.spotifycdn.com/'
UBOL='https://api.github.com/repos/uBlockOrigin/uBOL-home/releases?per_page=20'

def request(url):
    headers={'User-Agent':'SoruBrowser-build/1','Accept':'application/json' if 'api.github.com' in url else '*/*'}
    if 'api.github.com' in url and os.getenv('GH_TOKEN'): headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    return urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=180)
def get_json(url):
    with request(url) as f: return json.load(f)
def download(url,path,digest,algorithm='sha256'):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp'); h=hashlib.new(algorithm)
    with request(url) as f, temp.open('wb') as out:
        while chunk:=f.read(1024*1024): h.update(chunk); out.write(chunk)
    if not digest or h.hexdigest().lower()!=digest.lower():
        temp.unlink(missing_ok=True); raise RuntimeError('Checksum mismatch: '+url)
    temp.replace(path)
def cef_choice(index):
    candidates=[]
    for v in index['windows64']['versions']:
        for f in v['files']:
            name=f['name']; channel=v.get('channel',f.get('channel',''))
            if (channel=='beta' or '_beta' in name) and f.get('type')=='standard' and re.fullmatch(r'cef_binary_[A-Za-z0-9.+_-]+_windows64(?:_beta)?\.tar\.bz2',name):
                candidates.append((tuple(map(int,re.match(r'\d+\.\d+\.\d+',v['cef_version']).group().split('.'))),f.get('last_modified',''),v,f))
    if not candidates: raise RuntimeError('No official Windows x64 beta standard build; refusing stable fallback.')
    _,_,v,f=max(candidates,key=lambda x:(x[0],x[1])); return v,f

def ubol_choice(releases):
    for r in releases:
        if r.get('draft') or r.get('prerelease'): continue
        for a in r['assets']:
            if re.fullmatch(r'uBOLite_[\d.]+\.chromium(?:\.mv3)?\.zip',a['name']) and re.fullmatch(r'sha256:[a-fA-F0-9]{64}',a.get('digest') or ''):
                return r,a
    raise RuntimeError('No verifiable Chromium uBOL release found')

def safe_zip_extract(path,dest):
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            p=pathlib.PurePosixPath(i.filename.replace('\\','/'))
            if p.is_absolute() or '..' in p.parts or any(':' in x for x in p.parts) or (i.external_attr>>16)&0o170000==0o120000: raise RuntimeError('Unsafe ZIP entry')
        z.extractall(dest)

def run(*args):
    print('+',*map(str,args),flush=True); subprocess.run(list(map(str,args)),check=True)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--generator',default='Visual Studio 17 2022'); ap.add_argument('--prepare-only',action='store_true'); args=ap.parse_args()
    WORK.mkdir(exist_ok=True); DIST.mkdir(exist_ok=True)
    v,f=cef_choice(get_json(BASE+'index.json')); r,a=ubol_choice(get_json(UBOL))
    archive=WORK/f['name']; url=BASE+urllib.parse.quote(f['name'],safe='')
    download(url,archive,f['sha1'],'sha1')
    sdk=WORK/f['name'].removesuffix('.tar.bz2')
    if sdk.exists(): shutil.rmtree(sdk)
    with tarfile.open(archive,'r:bz2') as t: t.extractall(WORK,filter='data')
    if not (sdk/'tests/cefsimple/simple_app.cc').exists():
        dirs=[p for p in WORK.glob('cef_binary_*') if p.is_dir() and (p/'tests/cefsimple/simple_app.cc').exists()]
        if len(dirs)!=1: raise RuntimeError('Unexpected SDK directory')
        sdk=dirs[0]
    from patch_cef import patch
    patch(sdk)
    uzip=WORK/a['name']; download(a['browser_download_url'],uzip,a['digest'].split(':')[1]); ext=WORK/'ubol'; shutil.rmtree(ext,ignore_errors=True); ext.mkdir(); safe_zip_extract(uzip,ext)
    manifests=list(ext.rglob('manifest.json')); manifests=[p for p in manifests if json.loads(p.read_text(encoding='utf-8')).get('manifest_version')==3]
    if len(manifests)!=1: raise RuntimeError('Unexpected uBOL extension layout')
    ext=manifests[0].parent
    from oisd import generate
    oisd=WORK/'oisd'; stats=generate(oisd)
    meta={'cef':v['cef_version'],'chromium':v.get('chromium_version'),'cef_archive':f['name'],'cef_sha1':f['sha1'],'ubol':r['tag_name'],'ubol_sha256':a['digest'],'ubol_source':r.get('html_url'),'oisd':stats,'repository':os.getenv('GITHUB_REPOSITORY',''),'build_number':int(os.getenv('GITHUB_RUN_NUMBER','0')),'commit':os.getenv('GITHUB_SHA','local')}
    (DIST/'build-info.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    if args.prepare_only: return
    build=WORK/'build'; shutil.rmtree(build,ignore_errors=True)
    run('cmake','-S',sdk,'-B',build,'-G',args.generator,'-A','x64','-DUSE_SANDBOX=ON','-DUSE_INSTALLER=OFF')
    run('cmake','--build',build,'--config','Release','--target','cefsimple','--parallel','4')
    candidates=[p.parent for p in build.rglob('cefsimple.exe') if (p.parent/'libcef.dll').exists() and (p.parent/'cefsimple.dll').exists()]
    if len(candidates)!=1: raise RuntimeError('Sandbox bootstrap EXE + client DLL not found; refusing unsandboxed package')
    payload=DIST/'payload'; shutil.rmtree(payload,ignore_errors=True); shutil.copytree(candidates[0],payload,ignore=shutil.ignore_patterns('*.pdb','*.lib','*.exp','*.ilk'))
    # Keep paired upstream bootstrap names; branded launcher is Soru Browser.exe.
    shutil.copytree(ext,payload/'extensions/ubol'); shutil.copytree(oisd,payload/'extensions/oisd'); shutil.copytree(ROOT/'src/runtime',payload/'extensions/runtime')
    shutil.copy2(sdk/'LICENSE.txt',payload/'CEF-LICENSE.txt')
    shutil.copy2(DIST/'build-info.json',payload/'build-info.json')
    shutil.copy2(ROOT/'docs/THIRD_PARTY.md',payload/'THIRD_PARTY.md')
    shutil.copy2(ROOT/'LICENSE',payload/'SORU-LICENSE.txt')
    run('cmake','-S',ROOT/'src/launcher','-B',WORK/'launcher','-G',args.generator,'-A','x64')
    run('cmake','--build',WORK/'launcher','--config','Release')
    for n in ['Soru Browser.exe','Soru Settings.exe']:
        shutil.copy2(WORK/'launcher'/'Release'/n,DIST/n)
    shutil.copy2(ROOT/'scripts/update.ps1',DIST/'update.ps1')
    shutil.copy2(ROOT/'docs/USER.md',DIST/'README.txt')
    # Package a flat, portable install layout, with separate stable user profile.
    package=DIST/'Soru-Browser-Windows-x64.zip'
    with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in payload.rglob('*'):
            if p.is_file(): z.write(p,p.relative_to(DIST).as_posix())
        for n in ['Soru Browser.exe','Soru Settings.exe','update.ps1','README.txt']: z.write(DIST/n,n)
    print('Created',package)
if __name__=='__main__': main()
