#!/usr/bin/env python3
"""Create a text/code/input/numeric-only publication tree; never copy private data."""
import argparse,hashlib,json,shutil
from pathlib import Path
from materialize_inputs import decode
p=argparse.ArgumentParser();p.add_argument('output',type=Path);a=p.parse_args();r=Path(__file__).resolve().parents[1];out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
h=lambda b:hashlib.sha256(b).hexdigest()
for d in ['tools','inputs','results','builds']:(out/d).mkdir(exist_ok=True)
# Compact lossless inputs, with exact text digests checked before publishing.
index={'format':'Exact space-separated integer lines; controller runs use exclusive end. No ROM/state data.','files':{}}
for f in sorted((r/'inputs').glob('*.txt')):
 raw=f.read_bytes();rows=[list(map(int,l.split())) for l in raw.decode().splitlines() if l.strip()];entry={'sha256':h(raw),'line_count':len(rows)}
 if all(len(row)==2 for row in rows):
  runs=[]
  for frame,mask in rows:
   if runs and runs[-1][1]==frame and runs[-1][2]==mask:runs[-1][1]+=1
   else:runs.append([frame,frame+1,mask])
  entry['runs']=runs
 else:entry['rows']=rows
 assert decode(entry)==raw;index['files'][f.name]=entry
(out/'inputs/index.json').write_text(json.dumps(index,indent=2)+'\n')
# Keep captured/reconstructed labels. Controller content is in the digest-checked
# index, build metadata is deduplicated, local filesystem roots are not required.
for f in sorted((r/'results').glob('*-provenance.json')):
 q=json.loads(f.read_text())
 if q.get('exit_code')!=0:continue
 build=q.pop('build_metadata',None)
 if build:
  blob=json.dumps(build,sort_keys=True,separators=(',',':')).encode();key=h(blob);q['build_metadata_file']='../builds/'+key+'.json';(out/'builds'/(key+'.json')).write_text(json.dumps(build,indent=2)+'\n')
 options=q.get('options')
 if options:
  options.pop('input',None);options.pop('p2',None);options.pop('patch',None)
  if options.get('state'):options['state']=Path(options['state']).name
 if q.get('sfc_environment'):
  q['sfc_environment']={k:(Path(v).name if '/' in v else v) for k,v in q['sfc_environment'].items()}
 q['publication_note']='Exact input text is encoded losslessly in inputs/index.json; redundant inline input options omitted; local paths reduced to filenames; build metadata deduplicated. Original execution and reconstruction labels preserved.'
 (out/'results'/f.name).write_text(json.dumps(q,indent=2)+'\n')
for f in (r/'results').glob('*.json'):
 if f.name.endswith(('-provenance.json','-run.json')):continue
 shutil.copyfile(f,out/'results'/f.name)
for f in (r/'tools').iterdir():
 if f.suffix in ['.py','.cpp','.bml']:shutil.copyfile(f,out/'tools'/f.name)
for name in ['README-ja.txt','EXPANDED-VALIDATION.md','RESULTS-GUIDE.md']:
 if (r/name).exists():shutil.copyfile(r/name,out/name)
manifest={str(f.relative_to(out)):{'bytes':f.stat().st_size,'sha256':h(f.read_bytes())} for f in sorted(out.rglob('*')) if f.is_file() and f.name!='publication-manifest.json'}
assert all(Path(n).suffix in ['.py','.cpp','.bml','.json','.md','.txt'] and 'private' not in Path(n).parts for n in manifest)
(out/'publication-manifest.json').write_text(json.dumps({'files':manifest,'rom_state_binary_raw_trace_included':False},indent=2)+'\n');print(json.dumps({'files':len(manifest),'bytes':sum(v['bytes'] for v in manifest.values()),'inputs':len(index['files'])}))
