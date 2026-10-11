#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Private, isolated contract fixture; does not produce a playable title port."""
import json,hashlib,sys
from pathlib import Path
from core import *
def build_fixture(source,p,r,repeat=False,original_call=False,captured_code=None):
 require(len(r)==8 and r[7]==0,'fixture requires native captured context')
 require(r[4]==p['abi']['entry_d'] and r[6]==p['abi']['entry_dbr'],'captured D/DBR contract mismatch')
 if 'entry_decimal' in p['abi']:require(bool(r[5]&8)==p['abi']['entry_decimal'],'captured decimal mode mismatch')
 require([bool(r[5]&32),bool(r[5]&16)]==p['kernel']['entry_mx'],'captured width mismatch')
 image,interface,info=runtime(source,p,captured_code);l=p['layout'];extracted=p.get('source_image_policy','preserve-source')!='preserve-source'
 require(not(extracted and original_call),'extracted fixture does not contain the original mapped S-CPU program')
 rom=bytearray([255])*l['output_bytes'] if extracted else bytearray(source)+bytearray([255])*(l['output_bytes']-len(source))
 for window in p.get('scatter_job_contract',{}).get('rom_windows',[]):
  off,n=window['file_offset'],window['bytes'];rom[off:off+n]=source[off:off+n]
 c=install_boot(Code().emit(0x18,0xfb,0x78,0xd8),p,None)
 c.label("fixture_context")
 c.emit(0xe2,0x20).imm(0xa9,r[6]).emit(0x48,0xab,0xc2,0x30).imm(0xa9,r[4],2).emit(0x5b).imm(0xa2,r[1],2).imm(0xa0,r[2],2).emit(0xe2,0x20).imm(0xa9,r[5]).emit(0x48,0xc2,0x20).imm(0xa9,r[0],2).emit(0x28).addr(0x22,p['kernel']['source_pc'] if original_call else lorom_pc(l['interface_file_offset']),3)
 if repeat:c.addr(0x4c,(lorom_pc(l['boot_file_offset'])+c.labels['fixture_context'])&65535)
 else:c.emit(0xdb)
 boot=c.finish();require(len(boot)<0x200,'fixture boot overlap')
 for off,b in [(l['boot_file_offset'],boot),(l['interface_file_offset'],interface),(l['image_file_offset'],image)]:rom[off:off+len(b)]=b
 rom[0:4]=bytes([0x5c])+lorom_pc(l['boot_file_offset']).to_bytes(3,'little');rom[0x7ffc:0x7ffe]=b'\x00\x80';finalize_header(rom,'SA1 CONTRACT FIXTURE ',**p.get('fixture_allocation',{}))
 info.update(scope='isolated kernel fixture only; no game-loop integration',entry_pc=lorom_pc(l['interface_file_offset']),return_pc=lorom_pc(l['interface_file_offset']+info['interface_normal_return_offset']),reject_pc=lorom_pc(l['interface_file_offset']+info['interface_reject_return_offset']) if info['interface_reject_return_offset'] is not None else None,output_sha256=hashlib.sha256(rom).hexdigest());return rom,info
if __name__=='__main__':
 src,profile,case,out=sys.argv[1:];p=json.loads(Path(profile).read_text());r=json.loads(Path(case).read_text())['entry'];rom,info=build_fixture(Path(src).read_bytes(),p,r);Path(out).write_bytes(rom);print(json.dumps(info))
