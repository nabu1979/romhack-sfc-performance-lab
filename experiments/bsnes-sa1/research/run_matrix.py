#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
import hashlib,json,subprocess,sys
from pathlib import Path
from make_fixture import generate
R=Path(__file__).resolve().parent.parent;OUT=R/'runs';OUT.mkdir(exist_ok=True)
cases=[]
for kind in ['mvn','dma']:
 for n in [16,64,256,544,576,1024]:cases.append((kind,n,'rom','wram',False))
cases.append(('mvn',256,'rom','wram',True))
for kind in ['sa1','sa1dma']:
 for code in ['rom','iram']:
  for act in ['wram','rom','iram','bwram']:
   for n in ([0,16,256,576] if kind=='sa1' else [16,256,576]):cases.append((kind,n,code,act,False))
if len(sys.argv)>1 and sys.argv[1]=='smoke':cases=[cases[0],cases[6],('sa1',16,'rom','wram',False),('sa1',16,'iram','wram',False),('sa1dma',16,'rom','wram',False)]
rows=[]
for kind,n,code,act,deny in cases:
 name=f'{kind}-{n}-{code}-{act}'+('-deny' if deny else '')
 if len(sys.argv)>1:name=sys.argv[1]+'-'+name
 rom,meta=generate(kind,n,code,act,deny);rp=OUT/(name+'.sfc');rp.write_bytes(rom);dump=OUT/(name+'.bin');record=OUT/(name+'.resources.json')
 argv=[str(R/'build/sa1-probe'),str(rp),str(R/'research/manifest.bml'),str(dump),('sa1-'+code if kind.startswith('sa1') else kind)]
 rc=subprocess.call([sys.executable,str(R/'research/run_bounded.py'),'--record',str(record),'--']+argv)
 if rc:raise SystemExit(f'Bounded execution failed ({rc}): {name}')
 log=record.with_suffix('.log').read_text();ob=json.loads(log.strip().splitlines()[-1]);data=dump.read_bytes();assert len(data)==264192
 w=data[:131072];ir=data[131072:133120];bw=data[133120:];pattern=bytes((i*17+3)&255 for i in range(n))
 source_ok=w[0x1000:0x1400]==bytes((i*17+3)&255 for i in range(1024))
 if kind=='mvn':
  copied=ir[:n]==pattern and w[0x2000:0x2000+n]==pattern
  guards=ir[n:]==bytes([0x5a])*(2048-n) and w[0x2000+n:0x2800]==bytes([0xa5])*(2048-n)
  if deny:assert not copied and ir==bytes([0x5a])*2048 and w[0x2000:0x2000+n]==bytes([0x5a])*n
  else:assert copied
 elif kind=='dma':
  nr=meta['n_return'];copied=bw[:n]==pattern and w[0x2000:0x2000+nr]==pattern[:nr]
  guards=bw[n:]==bytes([0x96])*(131072-n) and w[0x2000+nr:0x2800]==bytes([0xa5])*(2048-nr);assert copied
 else:
  copied=bw[0x800:0x800+n]==pattern;guards=bw[1024:0x800]==bytes([0x96])*1024 and bw[0x800+n:]==bytes([0x96])*(131072-0x800-n);assert copied
  assert bw[:1024]==bytes((i*17+3)&255 for i in range(1024))
  if kind=='sa1dma':assert ir[0x300:0x300+n]==pattern and ir[0x300+n:0x700]==bytes([0x5a])*(1024-n)
 assert source_ok and guards
 ev=dict(ob['events']);assert len(ev)==len(ob['events']) and 1 in ev and 2 in ev and 255 in ev
 row={**meta,**ob,'name':name,'cpu_interval_mc':ev[2]-ev[1],'source_unchanged':source_ok,'guards_pass':guards,'payload_pass':copied,'negative_control_expected_failure':deny,'snapshot_sha256':hashlib.sha256(data).hexdigest(),'rom_sha256':hashlib.sha256(rom).hexdigest(),'sa1_interval_mc':ob['sa1_end']-ob['sa1_start'],'resources':json.loads(record.read_text())}
 if 3 in ev:row['cpu_return_interval_mc']=ev[3]-ev[2];row['cpu_roundtrip_mc']=ev[3]-ev[1]
 rows.append(row);(OUT/((sys.argv[1]+'-summary.json') if len(sys.argv)>1 else 'summary.json')).write_text(json.dumps(rows,indent=2)+'\n');print(name,row['cpu_interval_mc'],row['sa1_interval_mc'],flush=True)
