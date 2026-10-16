# SPDX-License-Identifier: GPL-3.0-only
"""Relocate the owner's M16/X16 DBR=1 mixed object/ROM descriptor reader.
Observed effective address 0x1fff is explicitly unsupported by the runtime guard."""
from build_rom import Code
START=0xf7ba;END=0xf81b
LENGTH={0xb9:3,0xeb:1,0x29:3,0x4a:1,0x69:3,0xaa:1,0xb5:2,0xf0:2,0x6b:1,0x22:4,0x95:2,0x38:1,0xed:3,0x18:1,0x6d:3,0x0a:1,0x75:2,0x25:2,0xa9:3,0x10:2}
def install(source,rom,put,off):
 for base,codebank in [(0x100000,0x11),(0x200000,0x31)]:
  rows=[];pc=START;mapping={};size=0
  while pc<END:
   op=source[off(pc)];n=LENGTH[op];b=bytes(rom[base+off(pc):base+off(pc)+n]);mapping[pc]=0x9000+size
   mixed=op==0xb9
   rows.append((pc,b,mixed));size+=4 if mixed else n;pc+=n
  assert pc==END
  out=bytearray()
  for pc,b,mixed in rows:
   if mixed:
    operand=int.from_bytes(source[off(pc)+1:off(pc)+3],'little');assert operand in [0,2,3]
    target=0x9200+operand*0x20;out.extend(bytes([0x22,target&255,target>>8,codebank]))
   elif b[0] in [0xf0,0x10]:
    target=pc+2+int.from_bytes(b[1:],'little',signed=True);delta=mapping[target]-(0x9000+len(out)+2);assert -128<=delta<=127;out.extend([b[0],delta&255])
   else:out.extend(b)
  put(0x119000,out,base)
  for pc in [START,0xf7cc]:
   target=mapping[pc];put(pc,[0x5c,target&255,target>>8,codebank],base)
  for operand in [0,2,3]:
   h=Code().emit(0x08).imm(0xc0,0x2000-operand,2).branch(0xb0,'rom').emit(0x28).addr(0xb9,0x6000+operand).emit(0x6b).label('rom').emit(0x28).addr(0xb9,operand).emit(0x6b)
   put(0x119200+operand*0x20,h.finish(),base)
