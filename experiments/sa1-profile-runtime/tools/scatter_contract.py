#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reviewed constant-table band fill, isolated I-RAM only; never a live gate.
The shape is reconstructed from semantic parameters, not copied ROM payloads.
"""
import hashlib
from core import Code,require

def shape(p):
 j=p['scatter_job_contract'];d=j['dp'];pos=j['positions_source_pc'];count=j['count_table_pc'];step=j['step_table_pc'];c=Code();c.base=p['kernel']['source_pc']&65535
 for value,dest in [(pos>>16,d['position']+2),(step>>16,d['step']+2),(count>>16,d['count']+2)]:c.imm(0xa9,value).imm(0x85,dest)
 c.emit(0xc2,0x20).imm(0xa9,pos&65535,2).imm(0x85,d['position']).imm(0xa9,count&65535,2).imm(0x85,d['count']).imm(0xa7,d['count']).emit(0x0a,0x0a,0xaa).imm(0xe6,d['count']).imm(0xe6,d['count']).imm(0xa9,step&65535,2).imm(0x85,d['step']).imm(0xa9,j['bands'],2).imm(0x85,d['outer']).imm(0xa0,0,2)
 c.label('outer').imm(0xb7,d['position']).emit(0x18).imm(0x67,d['step']).imm(0x97,d['position']).imm(0x85,d['value']).imm(0xa7,d['count']);call=len(c.b);c.absolute_fix.append((call+1,'helper'));c.addr(0x20,0)
 for field in ['step','count']:c.imm(0xe6,d[field]).imm(0xe6,d[field])
 c.emit(0xc8,0xc8).imm(0xc6,d['outer']).branch(0xd0,'outer').emit(0xe2,0x20);root_return=len(c.b);c.emit(0x60).label('helper').imm(0x85,d['inner']).label('inner').imm(0xa5,d['value']).addr(0x9f,j['scatter_source_base_pc'],3).emit(0xe8,0xe8,0xe8,0xe8).imm(0xc6,d['inner']).branch(0xd0,'inner');helper_return=len(c.b);c.emit(0x60)
 return bytes(c.finish()),dict(call=call,root_return=root_return,helper=c.labels['helper'],helper_return=helper_return)

def geometry(source,p):
 from source_mapping import source_pc
 j=p['scatter_job_contract'];windows=j['rom_windows']
 def romword(pc):
  covered=[w for w in windows if w['source_pc']<=pc and pc+2<=w['source_pc']+w['bytes']];require(len(covered)==1,'table word lacks one immutable ROM window');w=covered[0];off=w['file_offset']+pc-w['source_pc'];return int.from_bytes(source[off:off+2],'little')
 start=romword(j['count_table_pc']);counts=[romword(j['count_table_pc']+2+2*i) for i in range(j['bands'])];steps=[romword(j['step_table_pc']+2*i) for i in range(j['bands'])]
 require(all(0<n<=256 for n in counts),'band count must be finite positive');require(start*4+sum(counts)*4<=65535,'scatter X wraps');first=j['scatter_source_base_pc']+start*4;last=j['scatter_source_base_pc']+(start+sum(counts)-1)*4+2
 require(0x7e0000<=first<last<=0x800000,'scatter leaves WRAM');require(0x280<=j['scatter_device_first'] and j['scatter_device_first']+(sum(counts)-1)*4+2<=0x400,'scatter leaves private I-RAM')
 require(j['scatter_device_first']-start*4>=0,'worker base would underflow');return start,counts,steps

def expected_transfers(source,p):
 j=p['scatter_job_contract'];a=p['abi'];d=j['dp'];start,counts,steps=geometry(source,p)
 def t(w,v,n,method='cpu16',translation=None):
  r=dict(region='iram',wram_offset=w,device_offset=v,bytes=n,method=method)
  if translation:r['value_translation']=translation
  return r
 inputs=[t(j['positions_source_pc']-0x7e0000,j['positions_device_offset'],2*j['bands'])];outputs=[]
 # Exact disjoint semantic DP fields, including three-byte pointers.
 for field,width in [('count',3),('step',3),('value',2),('inner',2),('outer',2),('position',3)]:
  trans=dict(worker_value=j['positions_device_offset'],source_value=j['positions_source_pc']) if field=='position' else None
  outputs.append(t(a['entry_d']+d[field],d[field],width,'cpu8' if width&1 else 'cpu16',trans))
 outputs+=inputs
 first=j['scatter_source_base_pc']+start*4-0x7e0000
 outputs.extend(t(first+4*i,j['scatter_device_first']+4*i,2) for i in range(sum(counts)))
 return inputs,outputs

def validate_scatter(source,p):
 from source_mapping import source_pc
 j=p['scatter_job_contract'];k=p['kernel'];a=p['abi'];l=p['layout'];require(j.get('kind')=='constant-table-banded-fill-v1' and j.get('rts_root') is True,'unreviewed scatter kind')
 require(p['source_image_policy']=='isolated-rom-window-job' and p['integration_status']=='isolated-kernel-only','scatter has no live adapter');require(p['source']['mapper']=='lorom','ROM-window fixture only admits LoROM source windows');require(k.get('origin','rom')=='rom','scatter source must be immutable ROM')
 require(p.get('fixture_allocation')==dict(bwram_bytes=8192,battery=True),'isolated scatter requires explicit save allocation')
 require(p['isolation']==dict(original_save_access='excluded',fixture_memory='volatile-iram-only',rom_data_reads=True),'scatter save exclusion is mandatory')
 require(1<=j['bands']<=16,'unsupported band count');require(a['entry_d']>=0 and a['entry_d']<0x2000 and a['worker_d']==0 and a['entry_dbr']==a['worker_dbr']==0,'scatter D/DBR contract unsupported');require(a['entry_decimal'] is False and a['entry_e'] is False,'scatter requires native binary mode');require(a['pass_registers']=='a-x-y-p' and a['capture_exit']=='dynamic' and a['output_d_matches_entry'] is True and a['output_dbr_matches_entry'] is True,'scatter must preserve full caller ABI');require(k['entry_mx']==a['exit_mx']==[True,False] and k['return_opcode']==0x60,'scatter endpoint widths unsupported');require(a.get('worker_exit_d')==0,'explicit worker result D required')
 require('publication' not in p and 'dynamic_transfer' not in p and 'isolated_job_contract' not in p,'scatter cannot borrow another live/isolated contract')
 fields=j['dp'];require(set(fields)=={'position','count','step','value','inner','outer'},'unknown DP fields');used=set()
 for name,width in [('count',3),('step',3),('position',3),('value',2),('inner',2),('outer',2)]:
  f=fields[name];area=set(range(f,f+width));require(0<=f and f+width<=0x100 and a['entry_d']+f+width<=0x2000,'DP field leaves source WRAM/worker I-RAM');require(not area&used,'DP fields alias');used|=area
 require(0x7e0000<=j['positions_source_pc'] and j['positions_source_pc']+2*j['bands']<=0x800000 and (j['positions_source_pc']&65535)+2*j['bands']<=65536,'position array crosses WRAM bank');pos=set(range(j['positions_device_offset'],j['positions_device_offset']+2*j['bands']));require(min(pos)>=0 and max(pos)<0x100 and not pos&used,'position array aliases DP/reserved I-RAM')
 require(len(j['rom_windows'])==1,'one bounded immutable table window required')
 for w in j['rom_windows']:
  off,n=w['file_offset'],w['bytes'];require(0<n<=128 and off+n<=len(source) and source_pc(p['source'],off)==w['source_pc'] and (w['source_pc']&65535)+n<=65536,'invalid table window mapping');require(not (off<k['file_offset']+k['bytes'] and off+n>k['file_offset']),'table window overlaps executable code');require(hashlib.sha256(source[off:off+n]).hexdigest()==w['sha256'],'immutable table hash mismatch');require(4<=off and off+n<=l['boot_file_offset'] and not (off<0x8000 and off+n>0x7fc0),'table overlaps fixture reset/header/code')
 require((j['count_table_pc']&65535)+2*(j['bands']+1)<=65536 and (j['step_table_pc']&65535)+2*j['bands']<=65536,'table pointer wraps')
 start,counts,steps=geometry(source,p);expected_in,expected_out=expected_transfers(source,p);require(p['transfers']==dict(inputs=expected_in,outputs=expected_out),'transfers do not exactly express DP/position/scatter ownership')
 mapping={};reverse={}
 for t in expected_in+expected_out:
  for i in range(t['bytes']):
   v,w=t['device_offset']+i,t['wram_offset']+i;require(mapping.get(v,w)==w and reverse.get(w,v)==v,'RAM ownership alias');mapping[v]=w;reverse[w]=v
 stack=p['live_boot']['initial_scpu_stack'];require(0x100<=stack<=0x1fff and not set(reverse)&set(range(stack-63,stack+1)),'transfer overlaps CPU stack')
 code,sites=shape(p);require(k['bytes']==len(code) and k['relocate_internal_control'] is True,'scatter code/control contract mismatch');require(k['call_mx_by_offset']=={str(sites['call']):[False,False]} and k['return_mx_by_offset']=={str(sites['root_return']):[True,False],str(sites['helper_return']):[False,False]},'per-site width contract mismatch')
 required=[dict(offset=1,width=1,expected=j['positions_source_pc']>>16,replacement=0),dict(offset=15,width=2,expected=j['positions_source_pc']&65535,replacement=j['positions_device_offset']),dict(offset=82,width=3,expected=j['scatter_source_base_pc'],replacement=j['scatter_device_first']-start*4)]
 require(k['data_relocations']==required,'unknown scatter operand relocation');require(k['sha256']==hashlib.sha256(code).hexdigest(),'semantic shape and pinned code identity differ')

def audit_scatter(source,p,audit):
 code,sites=shape(p);k=p['kernel'];require(source[k['file_offset']:k['file_offset']+k['bytes']]==code,'source differs from closed semantic shape');require(audit['control']==[dict(offset=sites['call'],operand_width=2,target_offset=sites['helper'],opcode=0x20)],'unreviewed scatter control');require(sorted(audit['returns'])==[(sites['root_return'],0x60),(sites['helper_return'],0x60)],'unreviewed scatter returns')

def emit_result_guard(c,p):
 c.emit(0xc2,0x20).addr(0x9c,0x321a)
 for index,t in enumerate(p['transfers']['outputs']):
  if 'value_translation' not in t:continue
  v=t['value_translation']['worker_value'];c.emit(0xe2,0x20)
  for i in range(t['bytes']):c.addr(0xaf,0x003000+t['device_offset']+i,3).imm(0xc9,(v>>(8*i))&255).branch(0xf0,f'scatter_result_{index}_{i}').jump('guard_fail').label(f'scatter_result_{index}_{i}')
 c.emit(0xe2,0x20)
