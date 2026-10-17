from pathlib import Path
import shutil,json,hashlib,subprocess,sys,zipfile,zlib
R=Path(__file__).resolve().parent;S=R/'source';U=R/'upstream';B=R.parent/'sfc-bsnes-20261009'
for d in ['build','roms','runs','resources']: (R/d).mkdir(exist_ok=True)
m=json.loads((S/'passive-bus-hooks-provenance.json').read_text());base=R.parent/'sfc-sa1-partition-20261009/boundary/upstream'
for f in m['files']:assert hashlib.sha256((base/f['path']).read_bytes()).hexdigest()==f['base_sha256']
shutil.copytree(base,U)
subprocess.run(['patch','-p1','--batch','--forward','-i',str(S/'passive-bus-hooks.patch')],cwd=U,check=True)
for f in m['files']:assert hashlib.sha256((U/f['path']).read_bytes()).hexdigest()==f['observer_sha256']
s=(S/'chou-probe-v7.cpp').read_text().replace('static unsigned updates=0,shortUpdates=0,yields=0,nmis=0;','static unsigned updates=0,shortUpdates=0,yields=0,nmis=0;\nstatic unsigned updatePC=0x01b223,yieldPC=0x01a728,nmiPC=0x81f7;').replace('logicalPC==0x01b223','logicalPC==updatePC').replace('logicalPC==0x01a728','logicalPC==yieldPC').replace('logicalPC==0x0081f7','logicalPC==nmiPC')
s=s.replace('Host host(argv[1],argv[2],argv[3]);','Host host(argv[1],argv[2],argv[3]);if(host.rom.size()!=0x100000)return 60;nmiPC=host.rom[0x7fea]|host.rom[0x7feb]<<8;if(host.rom[0x7fd6]==2){updatePC=0x01b2a8;yieldPC=0x01a77e;}')
(S/'probe.cpp').write_text(s)
s=(S/'synthetic-save.hpp').read_text().replace('((i*73)^(i>>3)^(i>>8)^0x5a)^(complement?255:0)','0');(S/'synthetic-save.hpp').write_text(s)
z=zipfile.ZipFile(R.parent/'attachments/c8b0a954-1927-4431-aa5b-40e40c8ac07e/Chou Makai-Mura (J).zip');n=next(n for n in z.namelist() if n.lower().endswith(('.sfc','.smc')));original=z.read(n)
assert hashlib.sha256(original).hexdigest()=='514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378'
(R/'roms/original.sfc').write_bytes(original)
zp=R.parent/"attachments/93f2c998-5b93-4414-b20e-2b58ae9fdcd6/Super Ghouls 'N Ghosts - Enhanced Arthur Edition.zip"
assert hashlib.sha256(zp.read_bytes()).hexdigest()=='ce1ffed2a23ef49bd2e2c3a54470f4ccf1ad4e6453f1b84a40aea87eb0ae80e2';z=zipfile.ZipFile(zp)
for name,crc in [('enhanced-normal',0xda872543),('enhanced-fast',0x5e73e891)]:
 ns=[n for n in z.namelist() if n.endswith('.ips') and 'Japan' in n and ('[FastROM]' in n)==(name=='enhanced-fast')];assert len(ns)==1
 p=z.read(ns[0]);assert p[:5]==b'PATCH';i=5;b=bytearray(original)
 while p[i:i+3]!=b'EOF':
  off=int.from_bytes(p[i:i+3],'big');size=int.from_bytes(p[i+3:i+5],'big');i+=5
  if size:data=p[i:i+size];i+=size
  else:size=int.from_bytes(p[i:i+2],'big');data=bytes([p[i+2]])*size;i+=3
  b[off:off+size]=data
 assert zlib.crc32(b)==crc;(R/f'roms/{name}.sfc').write_bytes(b)
subprocess.run([sys.executable,str(S/'build_chou_fastrom.py'),str(R/'roms/original.sfc'),str(R/'roms/fastrom-v5.sfc')],check=True)
bml=(S/'lorom-1m.bml').read_text();(R/'roms/lorom.bml').write_text(bml)
bml=bml.replace('board: LOROM\n  memory','    memory type=RAM content=Save size=0x2000\nboard: LOROM\n  memory')+'  memory type=RAM content=Save\n    map address=70-7d,f0-ff:0000-7fff\n';(R/'roms/lorom-sram.bml').write_text(bml);(R/'roms/idle.txt').write_text('')
flags=['-std=c++17','-O2','-fno-strict-aliasing','-fwrapv','-Wno-multichar','-Wno-narrowing','-DGB_INTERNAL','-DGB_DISABLE_DEBUGGER','-DGB_DISABLE_CHEATS','-D_GNU_SOURCE','-DGB_VERSION="1.0.2"','-DNDEBUG','-I'+str(U),'-I'+str(U/'bsnes')]
def run(name,cmd):subprocess.run([sys.executable,str(S/'run_continuous_bounded.py'),'--record',str(R/f'resources/build-{name}.json'),'--',*cmd],check=True)
for i,f in [(22,'sfc/cpu/cpu.cpp'),(23,'sfc/smp/smp.cpp'),(24,'sfc/dsp/dsp.cpp'),(25,'sfc/ppu/ppu.cpp'),(28,'sfc/coprocessor/coprocessor.cpp'),(30,'processor/wdc65816/wdc65816.cpp'),(31,'processor/spc700/spc700.cpp')]:
 run(str(i),['g++','-c',str(U/'bsnes'/f),'-o',str(R/f'build/{i}.o'),*flags])
run('probe',['g++','-c',str(S/'probe.cpp'),'-o',str(R/'build/probe.o'),*flags])
objs=[str((R if i in [22,23,24,25,28,30,31] else B)/f'build/{i}.o') for i in range(33)]
run('link',['g++','-o',str(R/'probe'),*objs,str(R/'build/probe.o'),'-ldl','-lm','-pthread'])
