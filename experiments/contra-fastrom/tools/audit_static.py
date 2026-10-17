#!/usr/bin/env python3
"""Independent linear decode for this exact unchanged region, not whole-game proof."""
import argparse,hashlib,json,re
from pathlib import Path
from build_patch import build,CALLS,SOURCE_SHA256
p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('upstream',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
b=a.source.read_bytes();assert hashlib.sha256(b).hexdigest()==SOURCE_SHA256
text=(a.upstream/'bsnes/processor/wdc65816/disassembler.cpp').read_text();ops={int(o,16):(n,m) for o,n,m in re.findall(r'op\(0x([0-9a-f]+), "([^"]+)", (\w+)\)',text)}
lens={'implied':1}
for k in 'immediate direct directX directY indexedIndirectX indirectIndexedY indirect indirectLong indirectLongY relative stack stackIndirect'.split():lens[k]=2
for k in 'absolute absolutePC absoluteX absoluteY indirectPC indirectIndexedX indirectLongPC relativeWord move'.split():lens[k]=3
for k in 'absoluteLong absoluteLongX'.split():lens[k]=4
pc=0xe91b;m=x=False;decoded=[];edges=[];special=[]
while pc<0xeb7f:
 off=pc-0x8000;op=b[off];name,mode=ops[op];n=(2 if m else 3) if mode=='immediateA' else (2 if x else 3) if mode=='immediateX' else lens[mode]
 if mode in ['relative','relativeWord']:edges.append([pc,name,pc+n+int.from_bytes(b[off+1:off+n],'little',signed=True)])
 if name in ['jsr','jmp'] and mode=='absolutePC':edges.append([pc,name,int.from_bytes(b[off+1:off+3],'little')])
 if name in ['phk','per','pea'] or mode in ['stack','stackIndirect']:special.append([pc,name,mode])
 decoded.append((pc,name,mode,n))
 if name in ['rep','sep']:
  mask=b[off+1]
  if mask&0x20:m=name=='sep'
  if mask&0x10:x=name=='sep'
 pc+=n
starts={q[0] for q in decoded};fast=build(b);control=build(b,True)
assert pc==0xeb7f and len(decoded)==297 and all(t in starts for _,_,t in edges) and not special
assert fast[0x691b:0x6b7f]==b[0x691b:0x6b7f]
result={'source_sha256':SOURCE_SHA256,'range':'00:E91B–00:EB7E','region_sha256':hashlib.sha256(b[0x691b:0x6b7f]).hexdigest(),'instructions':len(decoded),'local_edges':len(edges),'local_edges_internal':True,'pbr_sensitive_stack_operations':special,'code_region_unchanged':True,'jsl_callsite_offsets':[f'{i:06X}' for i in sorted(CALLS)],'external_call':'00:EA63 remains JSL $00:EABF; original full 24-bit handler target retained','fast_sha256':hashlib.sha256(fast).hexdigest(),'slow_control_sha256':hashlib.sha256(control).hexdigest(),'changed_bytes':sum(x!=y for x,y in zip(b,fast)),'limitations':['Linear M/X decode independently agrees with observed instructions.','Does not prove all unobserved dynamic object handlers ignore their caller return-bank byte.','No whole-game or hardware guarantee.']}
a.output.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
