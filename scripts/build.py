"""Fetch newest official CEF stable/beta and uBOL assets, build upstream sample with Soru patch."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tarfile, urllib.request, urllib.parse, zipfile
from network_retry import retry
ROOT=pathlib.Path(__file__).resolve().parents[1]
WORK=ROOT/'work'; DIST=ROOT/'dist'
BASE='https://cef-builds.spotifycdn.com/'
UBOL='https://api.github.com/repos/uBlockOrigin/uBOL-home/releases?per_page=20'

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https": raise RuntimeError("Non-HTTPS redirect refused")
        redirected=super().redirect_request(req,fp,code,msg,headers,newurl)
        if redirected and urllib.parse.urlsplit(req.full_url).netloc != urllib.parse.urlsplit(newurl).netloc:
            redirected.remove_header('Authorization')
        return redirected

def request(url):
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!='https': raise RuntimeError('HTTPS download required')
    api=parsed.hostname=='api.github.com'
    headers={'User-Agent':'SoruBrowser-build/1','Accept':'application/json' if api else '*/*'}
    if api and os.getenv('GH_TOKEN'): headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
    return urllib.request.build_opener(SafeRedirect()).open(urllib.request.Request(url,headers=headers),timeout=180)
def get_json(url):
    def fetch():
        with request(url) as f: return json.load(f)
    return retry(fetch, 'Upstream metadata')
def download(url,path,digest,algorithm='sha256'):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp')
    def fetch():
        h=hashlib.new(algorithm)
        with request(url) as f, temp.open('wb') as out:
            while chunk:=f.read(1024*1024): h.update(chunk); out.write(chunk)
        if not digest or h.hexdigest().lower()!=digest.lower():
            raise RuntimeError('Checksum mismatch: '+url)
        temp.replace(path)
    try:
        retry(fetch, 'Upstream asset download')
    finally:
        temp.unlink(missing_ok=True)
def chromium_version(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d+\.\d+\.\d+\.\d+', value):
        raise ValueError('Invalid Chromium version: '+str(value))
    return tuple(map(int,value.split('.')))

def cef_choice(index):
    candidates=[]
    for v in index['windows64']['versions']:
        cv=v.get('cef_version','')
        match=re.fullmatch(r'(\d+\.\d+\.\d+)(?:\+g[0-9a-fA-F]+\+chromium-(\d+\.\d+\.\d+\.\d+))?',cv)
        if not match: continue
        chrome=v.get('chromium_version') or match.group(2)
        try: key=chromium_version(chrome)
        except ValueError: continue
        if match.group(2) and match.group(2)!=chrome: continue
        cef_key=tuple(map(int,match.group(1).split('.')))
        if cef_key[0]!=key[0]: continue
        for f in v['files']:
            name=f.get('name','')
            channel=v.get('channel') or f.get('channel') or ('beta' if name.endswith('_beta.tar.bz2') else 'stable')
            if channel not in ('stable','beta'): continue
            if f.get('type')!='standard' or name not in (f'cef_binary_{cv}_windows64.tar.bz2',f'cef_binary_{cv}_windows64_beta.tar.bz2'): continue
            if not re.fullmatch(r'[a-fA-F0-9]{40}',f.get('sha1','')): continue
            # Rank the whole Chromium version first; CEF patch second. Stable wins exact version ties.
            candidates.append((key,cef_key,channel=='stable',f.get('last_modified',''),name,dict(v,chromium_version=chrome,channel=channel),f))
    if not candidates: raise RuntimeError('No verifiable official Windows x64 stable/beta standard build.')
    _,_,_,_,_,v,f=max(candidates,key=lambda x:x[:5]); return v,f

def ensure_not_older(candidate, previous):
    if chromium_version(candidate)<chromium_version(previous):
        raise RuntimeError(f'Chromium downgrade refused: {candidate} < {previous}')

def guard_published_version(candidate, repo):
    # Check the newest published Soru release by run number, not GitHub's stable-only latest endpoint.
    releases=[]; page=1
    while True:
        batch=get_json(f'https://api.github.com/repos/{repo}/releases?per_page=100&page={page}')
        releases.extend(r for r in batch if not r.get('draft') and re.fullmatch(r'soru-beta-\d+',r.get('tag_name','')))
        if len(batch)<100: break
        page+=1
    if not releases: return
    release=max(releases,key=lambda r:int(r['tag_name'].split('-')[-1]))
    assets=[a for a in release.get('assets',[]) if a.get('name')=='build-info.json']
    if len(assets)!=1: raise RuntimeError('Published engine metadata missing; refusing unchecked downgrade')
    url=assets[0].get('browser_download_url','')
    if url!=f"https://github.com/{repo}/releases/download/{release['tag_name']}/build-info.json":
        raise RuntimeError('Unexpected published metadata URL')
    previous=get_json(url)
    ensure_not_older(candidate,previous.get('chromium'))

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

def plan_inputs():
    WORK.mkdir(exist_ok=True); DIST.mkdir(exist_ok=True)
    v,f=cef_choice(get_json(BASE+'index.json')); r,a=ubol_choice(get_json(UBOL))
    print('Selected CEF:',v.get('cef_version'),'Chromium:',v.get('chromium_version'),'Channel:',v.get('channel'),flush=True)
    if os.getenv('SORU_AUTO_RELEASE')=='true' and os.getenv('GITHUB_EVENT_NAME') not in ('pull_request','pull_request_target') and os.getenv('GITHUB_REPOSITORY'):
        guard_published_version(v['chromium_version'],os.environ['GITHUB_REPOSITORY'])
    from oisd import generate
    stats=generate(WORK/'oisd')
    inputs={'cef':f['name'],'cef_sha1':f['sha1'],'ubol_sha256':a['digest'],
            'oisd_rules_sha256':hashlib.sha256((WORK/'oisd'/'rules.json').read_bytes()).hexdigest(),
            'commit':os.getenv('GITHUB_SHA','local'), 'release':os.getenv('SORU_AUTO_RELEASE','false'),
            'attest':os.getenv('SORU_ATTEST','false')}
    fingerprint=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
    plan={'cef_version':v,'cef_file':f,'ubol_release':r,'ubol_asset':a,'oisd':stats,'fingerprint':fingerprint,'inputs':inputs}
    (WORK/'plan.json').write_text(json.dumps(plan),encoding='utf-8')
    return plan

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--generator',default='Visual Studio 17 2022'); ap.add_argument('--prepare-only',action='store_true'); ap.add_argument('--plan-only',action='store_true'); ap.add_argument('--use-plan',action='store_true'); args=ap.parse_args()
    WORK.mkdir(exist_ok=True); DIST.mkdir(exist_ok=True)
    plan=json.loads((WORK/'plan.json').read_text(encoding='utf-8')) if args.use_plan else plan_inputs()
    if args.plan_only: return
    v,f,r,a=(plan[k] for k in ('cef_version','cef_file','ubol_release','ubol_asset'))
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
    oisd=WORK/'oisd'; stats=plan['oisd']
    if hashlib.sha256((oisd/'rules.json').read_bytes()).hexdigest()!=plan['inputs']['oisd_rules_sha256']: raise RuntimeError('OISD plan mismatch')
    meta={'fingerprint':plan['fingerprint'],'cef':v['cef_version'],'chromium':v.get('chromium_version'),'cef_channel':v.get('channel'),'cef_archive':f['name'],'cef_sha1':f['sha1'],'ubol':r['tag_name'],'ubol_sha256':a['digest'],'ubol_source':r.get('html_url'),'oisd':stats,'repository':os.getenv('GITHUB_REPOSITORY',''),'build_number':int(os.getenv('GITHUB_RUN_NUMBER','0')),'commit':os.getenv('GITHUB_SHA','local')}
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
