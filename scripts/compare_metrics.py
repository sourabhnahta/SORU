"""Report sample changes, never turn noisy shared-runner samples into security gates."""
import json,os,pathlib
p=pathlib.Path(__file__).resolve().parents[1]/'dist'
current=json.loads((p/'smoke-metrics.json').read_text(encoding='utf-8-sig'))
previous=p/'previous-smoke-metrics.json'
lines=['### Soru startup sample','Not a controlled benchmark; shared runners vary.']
old=json.loads(previous.read_text(encoding='utf-8-sig')) if previous.exists() else {}
for name in ['startup_child_detect_ms','process_count','working_set_sum_bytes','cpu_seconds_sum']:
    v=current.get(name); b=old.get(name)
    lines.append(f'- {name}: {v}'+(f' (previous {b})' if b is not None else ''))
print('\n'.join(lines))
if os.getenv('GITHUB_STEP_SUMMARY'):
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:f.write('\n'.join(lines)+'\n')
