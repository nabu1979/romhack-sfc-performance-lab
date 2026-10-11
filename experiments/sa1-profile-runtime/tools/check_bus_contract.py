#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Validate every observed kernel CPU read/write, not only final RAM differences.

Passive CPU memory accesses only. This is not DMA/HDMA or whole-game ownership
coverage. Raw addresses/values remain private; only counts and digests publish.
"""
import collections,hashlib,json
from pathlib import Path
from core import require
from verify_cases import ranges

def check(p,job,stem,device=False):
 s=Path(stem);meta=json.loads(s.with_suffix(s.suffix+'.json').read_text());regs=meta['entry'];root=regs[3]
 origin=p['layout']['kernel_iram'] if device else p['kernel']['source_pc'];size=p['kernel']['bytes'];code=p.get('_device_code' if device else '_source_code');fetch_offsets=set();opcode_fetches=[]
 if code is not None:
  require(len(code)==size,'expected code extent mismatch')
  if not device:require(hashlib.sha256(code).hexdigest()==p['kernel']['sha256'],'expected source code identity mismatch')
 push_counts=collections.Counter();root_bytes=2 if p['kernel']['return_opcode']==0x60 else 3;stack_tokens={}
 fixups={f['source_wram_offset']+i:((f['source_value']>>(8*i))&255,(f['worker_value']>>(8*i))&255) for f in p.get('isolated_job_contract',{}).get('worker_input_fixups',[]) for i in range(f['bytes'])}
 for t in p['transfers']['outputs']:
  if 'value_translation' in t:
   f=t['value_translation']
   for i in range(t['bytes']):fixups[t['wram_offset']+i]=((f['source_value']>>(8*i))&255,(f['worker_value']>>(8*i))&255)
 internal_jsrs={a['offset'] for a in p.get('_audit_control',[]) if a['opcode']==0x20}
 inputs=ranges(p,'inputs');outputs=ranges(p,'outputs');written=set();counts=collections.Counter();data=[];stack=[];errors=[]
 rom=set()
 for a,n in job['descriptor_bus_ranges']+[job['source_bus_range']]:rom.update(range(a,a+n))
 def logical(address):
  bank=address>>16;lo=address&65535
  if device:
   if bank in [0,0x80] and lo<0x800:return ('iram',lo)
   if bank in [0x40,0x41]:return ('bwram',address-0x400000)
  else:
   if bank in [0x7e,0x7f]:return ('wram',address-0x7e0000)
   if (bank&0x7f)<0x40 and lo<0x2000:return ('wram',lo)
  return None
 def map_output(region,off):
  for d in ['inputs','outputs']:
   for t in p['transfers'][d]:
    if t['region']==region and t['device_offset']<=off<t['device_offset']+t['bytes']:return off-t['device_offset']+t['wram_offset']
  return None
 for line in Path(str(s)+'.bus.tsv').read_text().splitlines():
  pc,a,v,w=map(int,line.split());relpc=pc-origin;kind=None
  if not(0<=relpc<size):errors.append('instruction outside kernel');continue
  if origin<=a<origin+size:
   kind='instruction';
   if w:errors.append('kernel code write')
   fetch_offsets.add(a-origin)
   if a==pc and not w:opcode_fetches.append(pc)
   if code is not None and v!=code[a-origin]:errors.append('instruction fetch byte differs from audited image')
  elif a in rom:
   kind='immutable_rom'
   if w:errors.append('ROM write')
   data.append((relpc,'rom',a,v,w))
  else:
   loc=logical(a)
   if loc:
    region,off=loc
    # Exactly audited native stack: local scratch and caller return frame.
    if region==('iram' if device else 'wram') and root-31<=off<=root+root_bytes:
     kind='stack'
     if w and off>root:errors.append('write caller return frame')
     # Return target necessarily differs in isolated fixture; exclude its values.
     token=v
     if (p.get('isolated_job_contract',{}).get('internal_jsr_rts') or 'scatter_job_contract' in p) and w and relpc in internal_jsrs:
      ret=(pc+2)&65535;part=1-(push_counts[relpc]%2);push_counts[relpc]+=1
      if v!=((ret>>(8*part))&255):errors.append('invalid internal return push')
      token=('internal-return',relpc,part);stack_tokens[off]=(v,token)
     elif not w and off in stack_tokens:
      raw,token=stack_tokens[off]
      if v!=raw:errors.append('internal return frame corrupted')
     elif w:stack_tokens.pop(off,None)
     stack.append((relpc,off-root,None if off>root else token,w))
    else:
     ix=map_output(region,off) if device else off
     if ix is not None and ix in inputs|outputs:
      kind='game_data'
      if w:
       if ix not in outputs:errors.append('write input-only byte')
       written.add(ix)
      elif ix not in inputs|written:errors.append('read-before-write outside inputs')
      if ix in fixups:
       original,translated=fixups[ix]
       if v!=(translated if device else original):errors.append('pointer fixup value mismatch')
       v=original
      data.append((relpc,'ram',ix,v,w))
   if kind is None:errors.append('uncontracted effective bus address')
  counts[kind or 'unexpected']+=1
 if code is not None:require(meta.get('trace') and opcode_fetches==meta['trace'],'opcode fetch order/coverage differs from instruction trace')
 require(not errors,','.join(sorted(set(errors))))
 require(outputs<=written,'declared output never written')
 digest=lambda x:hashlib.sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
 return {'passed':True,'events':sum(counts.values()),'classes':dict(counts),'logical_data_events':len(data),'logical_data_sha256':digest(data),'logical_stack_sha256':digest(stack),'instruction_fetch_values_verified':code is not None,'distinct_instruction_bytes_observed':len(fetch_offsets),'output_bytes_written':len(written),'read_before_write_violations':0,'unexpected_effective_addresses':0},data,stack

def compare(p,job,cpu,sa):
 a,ad,ast=check(p,job,cpu);b,bd,bst=check(p,job,sa,True)
 checks={'ordered_data_reads_writes_equal':ad==bd,'normalized_stack_accesses_equal':ast==bst,'bus_class_census_equal':a['classes']==b['classes']}
 return {'passed':all(checks.values()),'checks':checks,'scpu':a,'sa1':b,'scope':'instruction CPU memory hooks while kernel active; excludes DMA/HDMA and other routines; instruction values checked only when audited code images supplied'}
