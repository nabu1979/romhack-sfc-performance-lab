"""Prepare text-only lab checkpoint entries; never include ROM/state/audio/images."""
import json,pathlib
r=pathlib.Path(__file__).resolve().parents[1]
files=set(['README-ja.txt','TECHNICAL.md','EXPANDED-VALIDATION.md','results/verification-scope.json','results/expanded-artifact-integrity.json','results/expanded-python-syntax.json','results/replay-b3-slogra-defeat-summary.json','results/chandelier-audio-analysis.md'])
for pat in ['tools/*.py','results/*-comparison.json','results/*-apu-normalized.json','results/chandelier-cross-audio*.json','results/b3-boss-validation.md','results/b3-*-provenance.json','results/m46b-chandelier-validation.md','results/m46b-chandelier-route-catalog.json','results/b3-gaibon-outcomes.json','results/b3-gaibon-combat-divergence.json']:
 for p in r.glob(pat):files.add(str(p.relative_to(r)))
for p in r.glob('results/*-provenance.json'):
 d=json.loads(p.read_text())
 if 'normal_input_steps' not in d:continue
 files.add(str(p.relative_to(r)))
 for x in d['normal_input_steps']:files.update([x['input'],x['run_record']])
# Include exact controller inputs and run records for each already generated comparison.
for f in list(files):
 if not f.endswith('-comparison.json'):continue
 prefix=pathlib.Path(f).name.removesuffix('-comparison.json')
 for p in r.glob('results/'+prefix+'*-run.json'):
  files.add(str(p.relative_to(r)));d=json.loads(p.read_text());a=d.get('argv',[])
  if len(a)==8:
   inp=r/'tools'/pathlib.Path(a[6]).name
   if inp.exists():files.add(str(inp.relative_to(r)))
entries=[]
for f in sorted(files):
 p=r/f
 assert p.suffix in ('.txt','.py','.md','.json') and not f.startswith('private'),f
 entries.append({'path':'experiments/dracula-oam-fastrom/'+f,'mode':'100644','type':'blob','content':p.read_text()})
(r/'private/checkpoint-entries.json').write_text(json.dumps(entries));print(len(entries))
