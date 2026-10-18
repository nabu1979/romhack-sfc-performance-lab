#!/usr/bin/env python3
"""Bridge protected unchanged-scope samples to final ROM with exact machine state."""
import hashlib,json,os,subprocess,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];env=dict(os.environ,CONTRA_ROM_DIR=str(r/'private/revision-v02'));reports=[]
for n in ['sarl-finisher','hard-final-heli','brain-finisher','brain-defeat','hard-ending','ending-cards','ending-credits1','ending-credits2']:
 source='final-'+n+'-fast';name='v02-'+n+'-fast'
 if not (r/'results'/(name+'-provenance.json')).exists():
  with (r/'results'/(name+'-carry.log')).open('w') as log:subprocess.run([sys.executable,str(r/'tools/replay_case.py'),source,'--name',name,'--memsel','0','--verify-state'],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
 old=r/'private'/source;new=r/'private'/name
 checks={ext:Path(str(old)+ext).read_bytes()==Path(str(new)+ext).read_bytes() for ext in ['.state','.av.csv','.oam.tsv','.wram']}
 pcs={int(line.split()[1],16) for line in Path(str(new)+'.unique.txt').read_text().splitlines()}
 changed_fetches=sorted(pcs & {0x8dbe,0xa864,0xff6d})
 # New observer fixes only I/O labels; non-I/O trace and machine state stay exact.
 assert all(checks.values()) and not changed_fetches,(n,checks,changed_fetches)
 reports.append({'name':name,'compared_case':source,'old_rom_sha256':json.loads((r/'results'/(source+'-provenance.json')).read_text())['rom_sha256'],'new_rom_sha256':json.loads((r/'results'/(name+'-provenance.json')).read_text())['rom_sha256'],'exact_file_equal':checks,'changed_instruction_entries_executed':changed_fetches,'state_sha256':hashlib.sha256(Path(str(new)+'.state').read_bytes()).hexdigest()});print(name,flush=True)
(r/'results/v02-carried-protected-scope.json').write_text(json.dumps({'pass':True,'method':'Final candidate rerun, unchanged complete machine state and AV/jobs. The source/control/fast comparison from the prior candidate is carried only for these proven unexecuted-change scopes.','cases':reports},indent=2)+'\n')
