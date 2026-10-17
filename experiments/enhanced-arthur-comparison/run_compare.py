from pathlib import Path
import subprocess,os,sys,json,hashlib,csv
R=Path(__file__).resolve().parent
names=sys.argv[1:] or ['enhanced-fast','enhanced-normal','original','fastrom-v5']
frames=int(os.environ.get('COMPARE_FRAMES','9600'));tag=os.environ.get('COMPARE_TAG','attract')
for name in names:
 enhanced=name.startswith('enhanced');stem=f'{name}-{tag}-{frames}'
 env={k:v for k,v in os.environ.items() if not k.startswith(('SFC_','CHOU_'))}
 if enhanced:env.update(SFC_SYNTHETIC_SAVE='0',SFC_SAVE_MAPPER='lorom')
 cmd=[str(R/'probe'),str(R/f'roms/{name}.sfc'),str(R/('roms/lorom-sram.bml' if enhanced else 'roms/lorom.bml')),str(R/'roms/ipl.rom'),str(frames),str(R/'runs'/stem),str(R/'roms/idle.txt'),'capture','ffffff','ffffff','0','-']
 record={'rom_sha256':hashlib.sha256(Path(cmd[1]).read_bytes()).hexdigest(),'manifest':Path(cmd[2]).read_text(),'frames':frames,'name':name,'fresh_sram':enhanced,'observer_source_sha256':hashlib.sha256((R/'source/probe.cpp').read_bytes()).hexdigest()}
 (R/f'resources/{stem}-inputs.json').write_text(json.dumps(record,indent=2))
 subprocess.run([sys.executable,str(R/'source/run_continuous_bounded.py'),'--record',str(R/f'resources/{stem}.json'),'--',*cmd],env=env,check=True)
 rows=list(csv.DictReader((R/f'runs/{stem}.updates.csv').open()));groups=[]
 for row in rows:
  if not groups or int(row['frame'])-int(groups[-1][-1]['frame'])>100:groups.append([])
  groups[-1].append(row)
 summary={'name':name,'frames':frames,'groups':[]}
 for g in groups:
  first,last=int(g[0]['frame']),int(g[-1]['frame']);span=last-first+1
  summary['groups'].append({'first':first,'last':last,'updates':len(g),'span':span,'non_update_frames':span-len(g),'max_gap':max([int(b['frame'])-int(a['frame']) for a,b in zip(g,g[1:])] or [0]),'mode':sorted(set(x['mode'] for x in g)),'first_camx':g[0]['camx'],'last_camx':g[-1]['camx']})
 (R/f'runs/{stem}.summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary),flush=True)
