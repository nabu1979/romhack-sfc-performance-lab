#!/usr/bin/env python3
"""v0.2: protect Stage4 flight and Sarl/final live HDMA timing.
Build from the exact original; v0.1 builder supplies unchanged scoped FastROM.
"""
import argparse,hashlib,importlib.util
from pathlib import Path
def build(source,base_build,slow_control=False):
 r=bytearray(base_build(source,slow_control))
 def edit(off,old,new):
  if r[off:off+len(old)]!=old or len(old)!=len(new):raise ValueError(f'Guard {off:06x}')
  r[off:off+len(old)]=new
 # Native HDMA descriptor11 initialization, M=16. Reproduce LDA11/STA46,
 # disable MEMSEL with an explicit bank00 byte store; restore A=11,N=Z=0,M=16.
 # No changes to X/Y/D/DB/S/C/V/D/I. This executes once before active table updates.
 edit(0x21024,bytes.fromhex('a90b008546'),bytes.fromhex('22a0ff00ea'))
 code=bytes.fromhex('a90b008546e220a9008f0d4200c220a90b006b')
 edit(0x7fa0,b'\xff'*len(code),code)
 # Common scene initialization clears descriptor46/44. Keep original-width STZs,
 # save P and A.low; byte MEMSEL store uses explicit bank00. Hidden A.high stays
 # untouched. PLA then PLP exactly restores original A/P for either M setting.
 edit(0xdbe,bytes.fromhex('64466444'),bytes.fromhex('226dff00'))
 code=bytes.fromhex('6446644408e22048a9')+bytes([0 if slow_control else 1])+bytes.fromhex('8f0d420068286b')
 edit(0x7f6d,b'\xff'*len(code),code)
 # Native Sarl phase0 call has DBR05. Preserve P/A and the exact return stack:
 # disable the bank05 I/O mirror byte, then tail-JML the original callee.
 # Protection lasts through roulette/final flight/ending until common scene init.
 edit(0xebe98,bytes.fromhex('22a89000'),bytes.fromhex('22b3ff00'))
 code=bytes.fromhex('08e2209c0d42285ca89000')
 edit(0x7fb3,b'\xff'*len(code),code)
 r[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');s=sum(r)&65535;r[0x7fdc:0x7fe0]=(s^65535).to_bytes(2,'little')+s.to_bytes(2,'little')
 return bytes(r)

def main():
 p=argparse.ArgumentParser();p.add_argument('original',type=Path);p.add_argument('output',type=Path);p.add_argument('--base-builder',type=Path,required=True);p.add_argument('--slow-control',action='store_true');a=p.parse_args()
 spec=importlib.util.spec_from_file_location('base_builder',a.base_builder);base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
 r=build(a.original.read_bytes(),base.build,a.slow_control)
 with a.output.open('xb') as f:f.write(r)
 print(hashlib.sha256(r).hexdigest())
if __name__=='__main__':main()
