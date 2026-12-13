"""Skip scheduled builds only when a completed successful run built identical inputs."""
import json,os,shutil
from build import plan_inputs,get_json,DIST

def prior_match(repo, fingerprint):
    base='https://api.github.com/repos/'+repo
    artifacts=get_json(base+'/actions/artifacts?name=Soru-Build-State&per_page=30')['artifacts']
    for a in artifacts:
        if a.get('expired'): continue
        run_id=(a.get('workflow_run') or {}).get('id')
        if not run_id: continue
        run=get_json(base+f'/actions/runs/{run_id}')
        if run.get('conclusion')!='success' or run.get('event')=='pull_request' or run.get('head_branch')!=os.environ.get('GITHUB_REF_NAME'): continue
        # Download with GitHub API token (redirect to short-lived artifact URL).
        # urllib otherwise forwards Authorization across redirects; use gh CLI instead.
        import subprocess,tempfile,pathlib
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['gh','run','download',str(run_id),'--repo',repo,'--name','Soru-Build-State','--dir',d],check=True)
            meta=json.loads((pathlib.Path(d)/'build-info.json').read_text(encoding='utf-8'))
            previous=pathlib.Path(d)/'smoke-metrics.json'
            if previous.exists(): shutil.copy2(previous,DIST/'previous-smoke-metrics.json')
        return meta.get('fingerprint')==fingerprint
    return False

def main():
    plan=plan_inputs(); skip=False
    if os.getenv('GITHUB_EVENT_NAME')=='schedule':
        try: skip=prior_match(os.environ['GITHUB_REPOSITORY'],plan['fingerprint'])
        except Exception as e: print('Previous state unavailable; building normally:',type(e).__name__)
    print('Input fingerprint:',plan['fingerprint'],'Skip:',skip)
    with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as out: out.write('needed='+str(not skip).lower()+'\n')
if __name__=='__main__': main()
