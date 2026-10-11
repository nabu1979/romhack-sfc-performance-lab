#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Original cartridge identity/mapping, separate from an isolated test image.

Kernel-only admission grants no full-game mapper, boot, battery or save adapter.
"""
import hashlib
from core import require

def source_pc(s,offset):
 require(0<=offset<s['bytes'],'source offset outside physical image')
 if s['mapper']=='lorom':
  require(offset<0x200000,'canonical low-bank LoROM source range not implemented')
  return (offset//0x8000)<<16 | (offset&0x7fff) | 0x8000
 require(s['mapper']=='hirom' and offset<0x400000,'source mapper not implemented')
 return 0xc00000+offset

def validate_source(source,p):
 s=p['source'];mapper=s['mapper'];require(mapper in ['lorom','hirom'],'unsupported source mapper')
 require(len(source)==s['bytes'],'source length mismatch');require(hashlib.sha256(source).hexdigest()==s['sha256'],'source hash mismatch')
 h=0x7fc0 if mapper=='lorom' else 0xffc0;require(s.get('header_offset',h)==h,'header location conflicts with source mapper')
 require(source[h+0x15]==s['mapmode']==(0x20 if mapper=='lorom' else 0x31),'source mapmode not admitted')
 require(source[h+0x16]==s['cartridge_type'] and s['cartridge_type'] in [0,2],'existing enhancement hardware is not admitted')
 require(source[h+0x1b]==s['header_revision'],'source revision mismatch')
 code=source[h+0x18];size=(1024<<code) if code else 0
 require(size==s.get('sram_bytes',0),'source SRAM extent must be explicit')
 require((s['cartridge_type']==0 and size==0) or (s['cartridge_type']==2 and size==0x2000),'only reviewed ROM-only or 8KiB battery source classes admitted')
 policy=p.get('source_image_policy','preserve-source')
 require(policy in ['preserve-source','extract-kernel-only','isolated-captured-job','isolated-rom-window-job'],'unknown source image strategy')
 if policy=='isolated-rom-window-job':
  require(isinstance(p.get('scatter_job_contract'),dict),'ROM-window extraction lacks reviewed job contract')
  return {'mapper':mapper,'header_offset':h,'source_battery':bool(size),'source_sram_bytes':size,'source_image_policy':policy,'source_image_bytes_preserved':False,'whole_game_mapping_admitted':False}
 if policy=='preserve-source':require(mapper=='lorom' and s['cartridge_type']==0 and not size,'no live mapper/battery adapter exists for this source')
 else:
  if policy=='isolated-captured-job':require(isinstance(p.get('isolated_job_contract'),dict) and p['kernel'].get('origin')=='captured-wram','captured policy lacks its closed job contract')
  q=p.get('isolation',{});require(p.get('integration_status')=='isolated-kernel-only','extracted-source profile is fixture-only')
  require(q.get('original_save_access')=='excluded' and q.get('fixture_memory')=='volatile-iram-only','save ownership not excluded')
  require(not p['kernel']['data_relocations'],'kernel-only extraction does not admit operand relocation')
  require(p['kernel'].get('require_full_byte_coverage') and 'sha256' in p['kernel'],'extraction needs exact audited leaf identity and coverage')
  require(q.get('rom_data_reads') is False,'kernel-only image cannot reproduce original ROM-table reads')
  require('dynamic_transfer' not in p and 'publication' not in p,'extracted-image live ownership not implemented')
  require(all(t['region']=='iram' and t['method']=='cpu16' for d in ['inputs','outputs'] for t in p['transfers'][d]),'extracted fixture cannot borrow BW-RAM/save storage')
 return {'mapper':mapper,'header_offset':h,'source_battery':bool(size),'source_sram_bytes':size,'source_image_policy':policy,'source_image_bytes_preserved':policy=='preserve-source','whole_game_mapping_admitted':False}

# Closed pure-addressing set for this extraction gate. DP operands must be
# explicitly mapped by the reviewed profile and checked in actual execution.
EXTRACTED_OPS={0x08,0x18,0x38,0x48,0x68,0x6b,0x0a,0x4a,0x88,0x8a,0x98,0xa8,0xaa,0xc8,0xca,0xe8,0xea,0xc2,0xe2,0xa9,0xa2,0xa0,0x85,0x84,0x86,0x64,0xa5,0xa4,0xa6}
def audit_extraction(p,audit,source):
 if p.get('source_image_policy')!='extract-kernel-only':return
 require(all(x['opcode'] in EXTRACTED_OPS for x in audit['instructions']),'extracted leaf has unadmitted address/control operation')
 require(not audit['control'] and not audit['reviewed_context_sites'],'extracted source requires a straight-line context-preserving leaf')
 k=p['kernel'];b=source[k['file_offset']:k['file_offset']+k['bytes']];m,x=k['entry_mx'];depth=0;written=set();seen_outputs=set()
 pairs={};reverse={}
 for direction in ['inputs','outputs']:
  for t in p['transfers'][direction]:
   for i in range(t['bytes']):
    d,w=t['device_offset']+i,t['wram_offset']+i
    require(d not in pairs or pairs[d]==w,'conflicting device transfer aliases');require(w not in reverse or reverse[w]==d,'conflicting source transfer aliases');pairs[d]=w;reverse[w]=d
 inputs={t['device_offset']+i:(t['wram_offset']+i) for t in p['transfers']['inputs'] for i in range(t['bytes'])}
 outputs={t['device_offset']+i:(t['wram_offset']+i) for t in p['transfers']['outputs'] for i in range(t['bytes'])}
 for ins in audit['instructions']:
  off,op=ins['offset'],ins['opcode']
  if op in [0x85,0x84,0x86,0x64,0xa5,0xa4,0xa6]:
   width=1 if (x if op in [0x84,0x86,0xa4,0xa6] else m) else 2
   write=op in [0x85,0x84,0x86,0x64]
   for i in range(width):
    src=(p['abi']['entry_d']+b[off+1]+i)&65535;dst=(p['abi']['worker_d']+b[off+1]+i)&65535
    require(src<0x2000 and dst<0x800,'extracted DP hits non-WRAM/source or non-I-RAM/worker')
    if write:
     require(outputs.get(dst)==src,'DP write is outside matching declared output');written.add(dst);seen_outputs.add(dst)
    else:require(inputs.get(dst)==src or dst in written and outputs.get(dst)==src,'DP read outside input or initialized output')
  if op in [0x08,0x48]:depth+=1 if op==0x08 or m else 2
  if op==0x68:depth-=1 if m else 2
  require(0<=depth<=32,'extracted scratch stack underflow or overflow')
  if op==0xc2:m=m and not(b[off+1]&32);x=x and not(b[off+1]&16)
  if op==0xe2:m=m or bool(b[off+1]&32);x=x or bool(b[off+1]&16)
  if op==0x6b:require(depth==0,'extracted leaf has unbalanced scratch stack')
 require(seen_outputs==set(outputs),'declared extracted output lacks a definite write')


def mirror(address,size):
 require(size>0,'empty physical memory');base=0;mask=1<<23
 while address>=size:
  while not address&mask:mask>>=1
  address-=mask
  if size>mask:size-=mask;base+=mask
  mask>>=1
 return base+address

def decode_source(s,address):
 require(0<=address<0x1000000,'bus address out of range');bank=address>>16;lo=address&65535
 if bank in (0x7e,0x7f):return ('wram',address-0x7e0000)
 if bank&0x7f<0x40 and lo<0x2000:return ('wram',lo)
 if s['mapper']=='hirom':
  if 0x20<=bank&0x7f<=0x3f and 0x6000<=lo<0x8000:return ('save',lo&0x1fff)
  if ((bank&0x7f)<0x40 and lo>=0x8000) or 0x40<=bank<=0x7d or bank>=0xc0:return ('rom',mirror(address,s['bytes']))
 elif s['mapper']=='lorom':
  if 0x70<=bank<=0x7d or bank>=0xf0:return ('save',lo&0x1fff)
  if (bank<=0x6f or 0x80<=bank<=0xef) and lo>=0x8000:return ('rom',mirror((address>>1&~0x7fff)|(address&0x7fff),s['bytes']))
 else:require(False,'unsupported source mapper')
 return ('other',None)

def save_physical_sa1(address,physical_bytes=8192,sbm=0):
 require(physical_bytes>0,'no physical BW-RAM');bank=address>>16;lo=address&65535
 if bank&0x7f<0x40 and 0x6000<=lo<0x8000:return mirror(sbm*8192+(lo&8191),physical_bytes)
 if 0x40<=bank<=0x4f:return mirror(address,physical_bytes)
 return None

def reject_save_overlap(address,length,physical_bytes=8192,sbm=0,save_bytes=8192):
 require(length>0 and 0<=address and address+length<=0x1000000,'bad proposed workspace range')
 for a in range(address,address+length):
  p=save_physical_sa1(a,physical_bytes,sbm)
  require(p is not None and p>=save_bytes,'workspace aliases owned persistent save or has no admitted BW mapping')

def validate_canary_manifest(rom,bml):
 """Explicitly synthetic fixture, not an original-cartridge save adapter."""
 import re
 require(rom[0x7fd5]==0x23 and rom[0x7fd6]==0x35 and rom[0x7fd8]==3,'synthetic battery header must be SA1+8KiB')
 require('board: SA1-RAM' in bml,'wrong synthetic board')
 m=re.search(r'^    memory type=ROM content=Program size=(\S+)\s*$',bml,re.M);require(m and int(m[1],0)==len(rom),'fixture ROM allocation mismatch')
 m=re.search(r'^    memory type=RAM content=Save size=(\S+)\s*\n((?:      [^\n]*\n)*)',bml,re.M);require(m and int(m[1],0)==8192 and 'volatile' not in m[2],'synthetic save must be exactly 8KiB nonvolatile')
 require(bml.count('memory type=RAM content=Save size=')==1,'ambiguous save allocation')
 require(len(rom)&(len(rom)-1)==0,'fixture checksum expects power-of-two image')
 require(int.from_bytes(rom[0x7fde:0x7fe0],'little')==sum(rom)&65535 and (int.from_bytes(rom[0x7fdc:0x7fde],'little')^int.from_bytes(rom[0x7fde:0x7fe0],'little'))==65535,'fixture checksum mismatch')
 return {'header_type':53,'physical_save_bytes':8192,'nonvolatile':True,'scope':'synthetic canary fixture only'}

