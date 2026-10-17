"""Linear decode audit, not a formal whole-game correctness proof."""
import re,json,hashlib,sys
from pathlib import Path
r=Path(__file__).resolve().parents[1];u=Path(sys.argv[1]);d=(u/'bsnes/processor/wdc65816/disassembler.cpp').read_text()
ops={int(a,16):(b,c) for a,b,c in re.findall(r'op\(0x([0-9a-f]+), "([^"]+)", (\w+)\)',d)}
lens={'implied':1}
for k in 'immediate direct directX directY indexedIndirectX indirectIndexedY indirect indirectLong indirectLongY relative stack stackIndirect'.split():lens[k]=2
for k in 'absolute absolutePC absoluteX absoluteY indirectPC indirectIndexedX indirectLongPC relativeWord move'.split():lens[k]=3
for k in 'absoluteLong absoluteLongX'.split():lens[k]=4
rom=(r/'private/original.sfc').read_bytes();fast=(r/'private/fast.sfc').read_bytes();pc=0x8d9f;m=x=True;decoded=[];edges=[]
while pc<0x8f63:
 off=pc-0x8000;op=rom[off];name,mode=ops[op];n=(2 if m else 3) if mode=='immediateA' else (2 if x else 3) if mode=='immediateX' else lens[mode]
 if mode in ['relative','relativeWord']:
  target=pc+n+int.from_bytes(rom[off+1:off+n],'little',signed=True);edges.append([pc,name,target])
 elif name in ['jsr','jmp'] and mode=='absolutePC':edges.append([pc,name,int.from_bytes(rom[off+1:off+3],'little')])
 decoded.append((pc,name,mode,n))
 if name in ['rep','sep']:
  mask=rom[off+1]
  if mask&0x20:m=name=='sep'
  if mask&0x10:x=name=='sep'
 pc+=n
starts={v[0] for v in decoded};out={'range':['008D9F','008F62'],'instruction_count':len(decoded),'decoded_end':hex(pc),'control_sites':len(edges),'all_targets_at_internal_instruction_boundaries':all(t in starts for _,_,t in edges),'region_bytes_unchanged':rom[0xd9f:0xf63]==fast[0xd9f:0xf63],'region_sha256':hashlib.sha256(rom[0xd9f:0xf63]).hexdigest(),'pbr_sensitive_or_indirect_control_ops':[(hex(p),n,md) for p,n,md,_ in decoded if n=='phk' or n in ['jsr','jmp','jml','jsl'] and md!='absolutePC'],'limitations':['linear M/X propagation, reviewed against traces; not formal verification','does not prove every game path, DMA/APU timing or physical cartridge speed','global MEMSEL safety also checked with dynamic high-ROM read counters']}
assert pc==0x8f63 and out['region_bytes_unchanged'] and out['all_targets_at_internal_instruction_boundaries']
(r/'results/static-oam-audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
