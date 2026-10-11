#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Private whole-game experiment with reviewed reset/call-site adapters.

This is not an admitted general live-port builder or finished release ROM.
An optional explicit SA-1 delay tests preemption without masking S-CPU IRQs.
"""
import json,sys,hashlib
from pathlib import Path
from core import *
def build(source,p,baseline=False,delay=0,copy_delay=0,omit_invalidation=False):
 image,interface,info=runtime(source,p);l=p['layout'];rom=bytearray(source)+bytearray([255])*(l['output_bytes']-len(source))
 if omit_invalidation:
  needle=bytes([0x9c])+p['publication']['wram_offset'].to_bytes(2,'little');at=interface.find(needle);require(at>=0,'invalidation not found');interface[at:at+3]=bytes([0xea])*3
 if copy_delay:
  require(0<copy_delay<=65535,'copy delay out of bounds');first=p['transfers']['outputs'][0];needle=bytes([0x8f])+(0x7e0000+first['wram_offset']).to_bytes(3,'little');at=interface.find(needle);require(at>=0,'first copyback not found');at+=4
  pause=bytes.fromhex('08 c2 30 da a2')+copy_delay.to_bytes(2,'little')+bytes.fromhex('ca d0 fd fa 28');interface[at:at]=pause;info['interface_normal_return_offset']+=len(pause);info['interface_bytes']=len(interface)
 # Native entry adapter: keep the earlier two emulation-mode STZ instructions.
 off=0x10e;prefix=bytes.fromhex('78 18 fb c2 10 a2 75 02 9a');require(source[off:off+len(prefix)]==prefix,'reviewed native reset adapter mismatch')
 c=install_boot(Code().emit(*prefix),p,0x008117);boot=c.finish();require(len(boot)<=0x200,'boot overlap')
 if delay:
  require(0<delay<=65535,'test delay out of bounds');worker=bytearray(image[0x300:0x300+info['worker_bytes']]);at=worker.find(bytes.fromhex('22 00 04 00'));require(at>=0,'worker root call not found');pause=bytes.fromhex('08 c2 30 48 da a2')+delay.to_bytes(2,'little')+bytes.fromhex('ca d0 fd fa 68 28');worker[at:at]=pause;require(len(worker)<=0x100,'delayed worker overlap');image[0x300:0x400]=worker+bytes([0xea])*(0x100-len(worker));info['worker_bytes']=len(worker)
 for at,data in [(l['boot_file_offset'],boot),(l['interface_file_offset'],interface),(l['image_file_offset'],image)]:rom[at:at+len(data)]=data
 rom[off:off+len(prefix)]=bytes([0x5c])+lorom_pc(l['boot_file_offset']).to_bytes(3,'little')+bytes([0xea])*(len(prefix)-4)
 for at in [0x802d,0xb1be]:
  require(source[at:at+4]==bytes.fromhex('22 93 85 01'),'original call boundary changed')
  if not baseline:rom[at:at+4]=bytes([0x22])+lorom_pc(l['interface_file_offset']).to_bytes(3,'little')
 finalize_header(rom,'SA1 PUBLICATION TEST ');info.update(scope='private whole-game interrupt contract experiment, not a release',baseline=baseline,test_sa1_delay_iterations=delay,test_copy_delay_iterations=copy_delay,intentional_omit_invalidation=omit_invalidation,boot_bytes=len(boot),entry_pc=lorom_pc(l['interface_file_offset']),return_pc=lorom_pc(l['interface_file_offset']+info['interface_normal_return_offset']),output_sha256=hashlib.sha256(rom).hexdigest());return rom,info
if __name__=='__main__':
 src,profile,out,baseline,delay=sys.argv[1:];rom,info=build(Path(src).read_bytes(),json.loads(Path(profile).read_text()),bool(int(baseline)),int(delay));Path(out).write_bytes(rom);print(json.dumps(info,indent=2))
