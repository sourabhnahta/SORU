"""Create a tiny declarative-only MV3 companion from OISD Small domains."""
import hashlib,json,pathlib,re,urllib.request
from network_retry import retry
URL='https://small.oisd.nl/domainswild2'
def parse(text):
    result=set()
    for raw in text.splitlines():
        s=raw.strip().lower()
        if not s or s.startswith(('#','!',';')): continue
        s=s.removeprefix('*.').removesuffix('.')
        if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',s):
            raise ValueError('Unexpected OISD line: '+s[:100])
        result.add(s)
    if not 1000<=len(result)<=200000: raise ValueError('Unexpected domain count')
    return sorted(result)
def generate(path):
    req=urllib.request.Request(URL,headers={'User-Agent':'SoruBrowser-build/1'})
    def fetch():
        with urllib.request.urlopen(req,timeout=90) as r: return r.read(20_000_000)
    raw=retry(fetch, 'OISD download')
    domains=parse(raw.decode('utf-8-sig'))
    path.mkdir(parents=True,exist_ok=True)
    # requestDomains matches a domain and subdomains. No JS or background worker.
    rules=[{'id':i//250+1,'priority':1,'action':{'type':'block'},'condition':{'requestDomains':domains[i:i+250]}} for i in range(0,len(domains),250)]
    (path/'rules.json').write_text(json.dumps(rules,separators=(',',':')),encoding='utf-8')
    manifest={'manifest_version':3,'name':'Soru Domain Protection (OISD Small)','version':'1.0.0','description':'Declarative domain blocking; no background script.','permissions':['declarativeNetRequest'],'host_permissions':['<all_urls>'],'declarative_net_request':{'rule_resources':[{'id':'oisd_small','enabled':True,'path':'rules.json'}]}}
    (path/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    (path/'SOURCE.txt').write_text('Source: '+URL+'\nSee https://oisd.nl/ for attribution and terms.\n',encoding='utf-8')
    return {'url':URL,'domains':len(domains),'sha256':hashlib.sha256(raw).hexdigest(),'rules':len(rules)}
