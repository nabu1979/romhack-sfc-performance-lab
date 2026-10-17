from pathlib import Path
import csv,json,hashlib,itertools
R=Path(__file__).resolve().parent;names=['original','fastrom-v5','enhanced-normal','enhanced-fast'];rows={};out={'conditions':{},'alignments':{}}
for n in names:
 stem=f'{n}-attract'+('-retry' if n=='fastrom-v5' else '')+'-9600'
 rec=json.loads((R/f'resources/{stem}.json').read_text());assert rec['returncode']==0 and not rec['timed_out']
 out['conditions'][n]={'summary':json.loads((R/f'runs/{stem}.summary.json').read_text()),'resource_record':rec,'inputs':json.loads((R/f'resources/{stem}-inputs.json').read_text()),'updates_sha256':hashlib.sha256((R/f'runs/{stem}.updates.csv').read_bytes()).hexdigest()}
 rows[n]=list(csv.DictReader((R/f'runs/{stem}.updates.csv').open()));assert len(rows[n])==3344
for a,b in itertools.combinations(names,2):
 d={}
 for k in ['camx','camy','slot','mode','oam']:
  ids=[i+1 for i,(x,y) in enumerate(zip(rows[a],rows[b])) if x[k]!=y[k]];d[k]={'different_count':len(ids),'ordinals':ids}
 ga=[int(y['frame'])-int(x['frame']) for x,y in zip(rows[a],rows[a][1:])];gb=[int(y['frame'])-int(x['frame']) for x,y in zip(rows[b],rows[b][1:])]
 # Ignore between-demo interval; compare missing-update location inside each demo.
 gapdiff=[i+2 for i,(x,y) in enumerate(zip(ga,gb)) if x<100 and y<100 and x!=y]
 out['alignments'][a+'__'+b]={'fields':d,'within_demo_gap_different_ordinals':gapdiff}
(R/'comparison.json').write_text(json.dumps(out,indent=2))
for k,v in out['alignments'].items():print(k,{f:q['different_count'] for f,q in v['fields'].items()},'gap_diff',len(v['within_demo_gap_different_ordinals']))
