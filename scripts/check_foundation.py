"""Dependency-free static checks; not a comprehensive secret or security scan."""
from pathlib import Path
import json,re
R=Path(__file__).resolve().parents[1]
checks={}
workflow=(R/'.github/workflows/ci.yml').read_text()
uses=re.findall(r'uses:\s*([^\s#]+)',workflow)
checks['pinned_external_actions']=bool(uses) and all(re.fullmatch(r'actions/(checkout|setup-node|setup-python)@[0-9a-f]{40}',u) for u in uses)
checks['least_privilege']='contents: read' in workflow and 'pull_request_target' not in workflow and 'secrets.' not in workflow and 'persist-credentials: false' in workflow
checks['frontend_lockfile_gate']='test -f package-lock.json' in workflow and 'npm ci' in workflow
checks['strict_typescript']=json.loads((R/'frontend/tsconfig.json').read_text())['compilerOptions']['strict'] is True
pkg=json.loads((R/'frontend/package.json').read_text())
checks['direct_dependency_exact_pins']=all(re.fullmatch(r'\d+\.\d+\.\d+',v) for k in ('dependencies','devDependencies') for v in pkg[k].values())
checks['demo_json_matches_fixture']=(R/'frontend/lib/mining-demo.json').read_bytes()==(R/'data/market_basket_expected.json').read_bytes()
checks['gitignore_env_and_data']=all(x in (R/'.gitignore').read_text().splitlines() for x in ['.env','.env.*','!.env.example','private-data/','raw-data/','node_modules/'])
checks['health_only_route_source']=set(re.findall(r'@app\.(?:get|post|put|delete)\(\'([^\']+)',(R/'backend/app/main.py').read_text()))=={'/health','/ready'}
for key,result in checks.items(): print(('PASS' if result else 'FAIL'),key)
assert all(checks.values())
print(f'{len(checks)} static foundation checks passed.')
