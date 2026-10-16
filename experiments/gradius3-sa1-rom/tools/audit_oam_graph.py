#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite width-aware 65816 CFG audit, without publishing ROM bytes."""
from collections import deque
import argparse,hashlib,json
from pathlib import Path
ROM_SHA='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
CALLS={0x22:0x537,0x28:0x52f,0x30:0x52f,0x36:0x537,0x157:0x58f,0x163:0x58f,0x16f:0x58f,0x183:0x58f}
JUMPS={0x210:0x697,0x218:0x697,0x29f:0x5c7,0x2a3:0x5ae}
def audit_block(b):
 base=0x8ef1
 rows=['222222221M113334','2222222213113334','324222221M113334','2222222213113334','122232221M113334','2222322213114334','123222221M113334','2222222213113334','223222221M113334','2222222213113334','X2X222221M113334','2222222213113334','X22222221M113334','2222222213113334','X22222221M113334','2222322213113334']
 assert all(len(r)==16 for r in rows);lengths=''.join(rows)
 branches={0x10,0x30,0x50,0x70,0x90,0xb0,0xd0,0xf0,0x80,0x82}
 forbidden={0x00,0x02,0x20,0x28,0x2b,0x40,0x44,0x54,0x5b,0x5c,0x60,0x6c,0x7c,0x9a,0xcb,0xdb,0xdc,0xfb,0xfc}
 queue=deque([(0,False,False)]);seen=set();decoded={};covered={};calls={};jumps={};returns=set()
 while queue:
  off,m,x=queue.popleft()
  if (off,m,x) in seen:continue
  seen.add((off,m,x));assert 0<=off<len(b);op=b[off];assert op not in forbidden
  spec=lengths[op];n=(2 if (m if spec=='M' else x) else 3) if spec in 'MX' else int(spec)
  assert off+n<=len(b);assert off not in decoded or decoded[off]==(op,n);decoded[off]=(op,n)
  for pos in range(off,off+n):assert pos not in covered or covered[pos]==off;covered[pos]=off
  arg=int.from_bytes(b[off+1:off+n],'little')
  if op==0xc2:m=m and not(arg&0x20);x=x and not(arg&0x10)
  if op==0xe2:m=m or bool(arg&0x20);x=x or bool(arg&0x10)
  if op==0x6b:assert not m and not x;returns.add(off);continue
  if op in branches:
   queue.append((off+n+int.from_bytes(b[off+1:off+n],'little',signed=True),m,x))
   if op in (0x80,0x82):continue
  if op in (0x22,0x4c):
   assert not m and not x;target=arg-base;assert 0<=target<len(b)
   (calls if op==0x22 else jumps)[off]=target+0x400;queue.append((target,m,x))
   if op==0x4c:continue
  queue.append((off+n,m,x))
 assert calls==CALLS and jumps==JUMPS and returns=={0x71,0x12e,0x1bc}
 assert len(decoded)==len(seen)==314 and set(covered)==set(range(678))
 return {'instruction_sites':314,'width_states':314,'covered_bytes':678,'all_bytes_have_one_instruction_owner':True,'calls':{hex(k):hex(v) for k,v in sorted(calls.items())},'jumps':{hex(k):hex(v) for k,v in sorted(jumps.items())},'calls_and_returns_are_M16_X16':True,'scope':'complete structural CFG, not universal semantic branch/path feasibility'}
def audit_rom(rom):
 assert hashlib.sha256(rom).hexdigest()==ROM_SHA
 return audit_block(rom[0xef1:0x1197])
def audit_transform(source,output):
 audit=audit_rom(source);a=source[0xef1:0x1197];b=output[0x81000:0x81000+678]
 expected=bytearray(a)
 for off,target in CALLS.items():expected[off+1:off+4]=target.to_bytes(3,'little')
 for off,target in JUMPS.items():expected[off+1:off+3]=target.to_bytes(2,'little')
 expected[0x11]=0x40
 for off in [0xa8,0x137,0x140]:expected[off+1:off+4]=(int.from_bytes(a[off+1:off+4],'little')+0x6000).to_bytes(3,'little')
 assert b==expected;audit.update(transformed_block_exact=True,modified_block_bytes=sum(x!=y for x,y in zip(a,b)))
 return audit
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--output-rom');p.add_argument('--report',required=True);a=p.parse_args();source=Path(a.source).read_bytes();r=audit_transform(source,Path(a.output_rom).read_bytes()) if a.output_rom else audit_rom(source);Path(a.report).write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))

