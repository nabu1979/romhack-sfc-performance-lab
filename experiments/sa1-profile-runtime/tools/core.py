#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Restricted profile-driven SA-1 kernels. Contains no game IDs or addresses.

A profile is an explicit audited contract, not an automatically inferred proof.
Unsupported instructions/mapping/context are rejected rather than guessed.
"""
import hashlib,json,struct,copy
from collections import deque
class ContractError(ValueError): pass
def require(v,msg):
 if not v:raise ContractError(msg)
class Code:
 def __init__(self):self.b=bytearray();self.labels={};self.fix=[];self.absolute_fix=[];self.base=0
 def emit(self,*b):self.b.extend(b);return self
 def imm(self,op,v,w=1):return self.emit(op,*v.to_bytes(w,'little'))
 def addr(self,op,v,w=2):return self.imm(op,v,w)
 def label(self,n):require(n not in self.labels,'duplicate label');self.labels[n]=len(self.b);return self
 def branch(self,op,n):self.fix.append((len(self.b)+1,n));return self.emit(op,0)
 def jump(self,n):self.absolute_fix.append((len(self.b)+1,n));return self.emit(0x4c,0,0)
 def store(self,a,v):return self.imm(0xa9,v).addr(0x8d,a)
 def finish(self):
  for p,n in self.fix:
   d=self.labels[n]-p-1;require(-128<=d<=127,'relative branch overflow');self.b[p]=d&255
  for p,n in self.absolute_fix:self.b[p:p+2]=(self.base+self.labels[n]).to_bytes(2,"little")
  return self.b

def lorom_pc(off):
 require(0<=off<0x200000,'this runtime currently admits LoROM offsets below 2 MiB')
 return (off//0x8000)<<16|(off&0x7fff)|0x8000

def admit(source,p):
 require(p.get('schema_version')==1,'unknown profile schema')
 from source_mapping import validate_source,source_pc
 source_info=validate_source(source,p);s=p['source'];extracted=source_info['source_image_policy']!='preserve-source'
 k=p['kernel'];require(k['return_opcode'] in [0x60,0x6b] and (k['return_opcode']==0x6b or (p.get('isolated_job_contract',{}).get('rts_root') is True or p.get('scatter_job_contract',{}).get('rts_root') is True)),'root return has no reviewed ABI');require(k['file_offset']>=0 and k['bytes']>0 and k['file_offset']+k['bytes']<=len(source),'kernel outside source')
 require(not (k.get('call_mx_by_offset') or k.get('return_mx_by_offset')) or 'scatter_job_contract' in p,'per-site widths require a reviewed scatter contract')
 bank_bytes=0x8000 if s['mapper']=='lorom' else 0x10000
 require(k['file_offset']//bank_bytes==(k['file_offset']+k['bytes']-1)//bank_bytes,'source kernel crosses its mapping bank boundary')
 if k.get('origin')=='captured-wram':
  require(source_info['source_image_policy']=='isolated-captured-job' and k['source_pc']==0x7e0000+k['file_offset'] and k['file_offset']+k['bytes']<=0x20000,'captured WRAM code identity mismatch')
 else:require(source_pc(s,k['file_offset'])==k['source_pc'],'kernel mapping mismatch')
 a=p['abi'];require(not a['entry_e'],'emulation mode is not admitted')
 require(a['capture_exit'] in ('known-m16-x16','dynamic'),'unknown result ABI')
 if a['capture_exit']=='known-m16-x16':require(a['exit_mx']==[False,False],'result widths inconsistent')
 require(a['output_dbr_matches_entry'],'caller DBR-changing kernels need an adapter')
 require(a['output_d_matches_entry'] or isinstance(a.get('exit_d'),int) and 0<=a['exit_d']<=65535,'D-changing kernel needs explicit constant output contract')
 require(all(isinstance(a[n],int) and 0<=a[n]<=65535 for n in ('entry_d','worker_d')),'D contract out of range')
 require(isinstance(a['worker_dbr'],int) and (0<=a['worker_dbr']<=0x3f or 0x80<=a['worker_dbr']<=0xbf),'worker DBR must retain mailbox mirrors')
 require(isinstance(a['entry_dbr'],int) and 0<=a['entry_dbr']<=255,'entry DBR out of range')
 require(a.get('scpu_mailbox_dbr_adapter') is True or (a['entry_dbr']&0x7f)<0x40,'entry DBR needs an explicit mailbox adapter')
 require(a['pass_registers'] in ('p-only','a-x-y-p'),'unknown input ABI')
 allocation=p.get('fixture_allocation',{'bwram_bytes':0x20000,'battery':False});require(set(allocation)=={'bwram_bytes','battery'} and allocation['bwram_bytes'] in [0x2000,0x20000] and isinstance(allocation['battery'],bool),'unsupported fixture allocation')
 l=p['layout'];require(l['kernel_iram']==0x400 and l['worker_iram']==0x700 and l['mailbox_iram']==0x200 and l['sa1_stack_top']==0x1ef,'unsupported reserved layout')
 require(l['image_bytes']==0x400 and k['bytes']<=0x300,'kernel overlaps worker')
 require(0x100000<=l['output_bytes']<=0x200000 and l['output_bytes']&(l['output_bytes']-1)==0,'target fixture ROM must be supported power of two')
 if not extracted:require(len(source)<l['output_bytes'],'preserved source ROM must be expanded')
 require((extracted or l['boot_file_offset']>=len(source)) and l['boot_file_offset']+0x200<=l['interface_file_offset'],'boot placement overlap')
 require(l['interface_file_offset']+0xe00<=l['image_file_offset'] and l['image_file_offset']+l['image_bytes']<=l['output_bytes'],'code placement overlap')
 for key,size in [('boot_file_offset',0x200),('interface_file_offset',0xe00),('image_file_offset',l['image_bytes'])]:
  require(l[key]//0x8000==(l[key]+size-1)//0x8000,'code/image may not cross a LoROM file-bank boundary')
 uses_dma=False
 for direction in ('inputs','outputs'):
  for t in p['transfers'][direction]:
   n=t['bytes'];w=t['wram_offset'];d=t['device_offset'];require(n>0 and w>=0 and w+n<=0x20000,'WRAM transfer bounds')
   require(t['region'] in ('iram','bwram') and t['method'] in ('cpu8','cpu16','dma'),'unknown transfer')
   if t['region']=='iram':require((d>=0 and d+n<=0x100) or (d>=0x280 and d+n<=0x400),'I-RAM data would overlap stack/mailbox/code');require(t['method'] in ('cpu8','cpu16'),'I-RAM DMA not implemented')
   else:require(d>=0 and d+n<=0x20000,'BW-RAM bounds')
   if t['method']=='dma':
    uses_dma=True;require(w+n<=0x10000 and d==w and n<=0xffff,'DMA strategy requires equal low-bank offsets')
   elif t['method']=='cpu16':require(not (n&1),'cpu16 transfers must have even lengths')
   require('value_translation' not in t or direction=='outputs' and 'scatter_job_contract' in p,'unreviewed output value translation')
 if uses_dma:require(p['transfers'].get('dma_channel')==0 and p['transfers'].get('requires_hdma_disabled'),'DMA0 ownership/HDMA contract missing')
 if 'publication' in p:
  from publication_contract import validate_publication
  validate_publication(p)
 if 'dynamic_transfer' in p:
  from dynamic_contract import validate_dynamic
  validate_dynamic(p)
 if 'isolated_job_contract' in p:
  from isolated_job import validate_job
  validate_job(p)
 if 'scatter_job_contract' in p:
  from scatter_contract import validate_scatter
  validate_scatter(source,p)
 return {'admitted':True,'source_contract':source_info,'mapper':s['mapper'],'existing_special_chip':False,'uses_dma0':uses_dma,'admission_does_not_prove_full_game_safety':True}

LENGTH_ROWS=['222222221M113334','2222222213113334','324222221M113334','2222222213113334','122232221M113334','2222322213114334','123222221M113334','2222222213113334','223222221M113334','2222222213113334','X2X222221M113334','2222222213113334','X22222221M113334','2222222213113334','X22222221M113334','2222322213114334']
LENGTHS=''.join(LENGTH_ROWS)
BRANCHES={0x10,0x30,0x50,0x70,0x90,0xb0,0xd0,0xf0,0x80,0x82}
CONTEXT_OPS={0x2b,0x5b,0x9a}
FORBIDDEN={0x00,0x02,0x1b,0x20,0x28,0x3b,0x60,0xba,0x40,0x44,0x4b,0x54,0x62,0x6c,0x7c,0xcb,0xdb,0xdc,0xfb,0xfc}|set(range(0x03,0x100,0x10))
def audit_kernel(source,p):
 k=p['kernel'];b=source[k['file_offset']:k['file_offset']+k['bytes']];require('sha256' not in k or hashlib.sha256(b).hexdigest()==k['sha256'],'kernel hash mismatch');base=k['source_pc'];boundary=tuple(k['entry_mx']);q=deque([(0,*boundary)]);seen=set();decoded={};covered={};control=[];context=[];returns=[]
 while q:
  off,m,x=q.popleft()
  if (off,m,x) in seen:continue
  seen.add((off,m,x));require(0<=off<len(b),'control leaves kernel')
  op=b[off];allowed_internal=p.get('isolated_job_contract',{}).get('internal_jsr_rts') is True or 'scatter_job_contract' in p;require(op not in (FORBIDDEN-{0x20,0x60} if allowed_internal else FORBIDDEN),'unsupported context/control instruction')
  if op in CONTEXT_OPS:
   require(op in k.get('allow_context_opcodes',[]),'context-changing instruction needs explicit reviewed contract');context.append(off)
  spec=LENGTHS[op];n=(2 if (m if spec=='M' else x) else 3) if spec in 'MX' else int(spec)
  require(off+n<=len(b),'instruction exceeds kernel');require(off not in decoded or decoded[off]==(op,n),'ambiguous M/X decoding');decoded[off]=(op,n)
  for pos in range(off,off+n):require(pos not in covered or covered[pos]==off,'overlapping instruction decode');covered[pos]=off
  arg=int.from_bytes(b[off+1:off+n],'little')
  if op==0xc2:m=m and not(arg&0x20);x=x and not(arg&0x10)
  if op==0xe2:m=m or bool(arg&0x20);x=x or bool(arg&0x10)
  if op in (0x60,0x6b):require((m,x)==tuple(k.get('return_mx_by_offset',{}).get(str(off),p['abi']['exit_mx'])),'return width contract mismatch');returns.append((off,op));continue
  if op in BRANCHES:
   q.append((off+n+int.from_bytes(b[off+1:off+n],'little',signed=True),m,x))
   if op in (0x80,0x82):continue
  if op in (0x20,0x22,0x4c,0x5c):
   require((m,x)==tuple(k.get('call_mx_by_offset',{}).get(str(off),boundary)),'internal control must satisfy declared width contract')
   target=(arg if n==4 else (base&0xff0000)|arg)-base;require(0<=target<len(b),'external call/jump needs separate contract')
   control.append({'offset':off,'operand_width':n-1,'target_offset':target,'opcode':op});q.append((target,m,x))
   if op in (0x4c,0x5c):continue
  q.append((off+n,m,x))
 require(returns and any(op==k['return_opcode'] for _,op in returns),'expected return missing')
 if k.get('require_full_byte_coverage'):require(len(covered)==len(b),'unclassified bytes in kernel')
 if 'expected_instruction_sites' in k:require(len(decoded)==k['expected_instruction_sites'],'instruction census changed')
 return {'instructions':[{'offset':off,'opcode':op,'bytes':n} for off,(op,n) in sorted(decoded.items())],'instruction_sites':len(decoded),'width_states':len(seen),'covered_bytes':len(covered),'kernel_bytes':len(b),'control':control,'returns':returns,'reviewed_context_sites':sorted(set(context)),'scope':'restricted structural CFG; data/stack ownership is a separate profile and live verification obligation'}
def relocate(source,p,captured_code=None):
 if p['kernel'].get('origin')=='captured-wram':
  require(captured_code is not None and len(captured_code)==0x20000,'captured WRAM code payload is required');source=captured_code
 a=audit_kernel(source,p)
 if 'scatter_job_contract' in p:
  from scatter_contract import audit_scatter
  audit_scatter(source,p,a)
 if 'isolated_job_contract' in p:
  from isolated_job import validate_job_kernel
  validate_job_kernel(source,p,a)
 from source_mapping import audit_extraction
 audit_extraction(p,a,source)
 k=p['kernel'];b=bytearray(source[k['file_offset']:k['file_offset']+k['bytes']]);base=p['layout']['kernel_iram']
 if k['relocate_internal_control']:
  for c in a['control']:b[c['offset']+1:c['offset']+1+c['operand_width']]=(base+c['target_offset']).to_bytes(c['operand_width'],'little')
 patched=set()
 for f in k['data_relocations']:
  at=f['offset'];w=f['width'];require(w in (1,2,3),'unsupported relocation width')
  owners=[v for v in a['instructions'] if v['offset']<at and at+w<=v['offset']+v['bytes']]
  require(len(owners)==1,'data relocation must stay inside one instruction operand')
  require(owners[0]['opcode'] not in BRANCHES|CONTEXT_OPS|{0x20,0x22,0x4c,0x5c,0xc2,0xe2},'data relocation cannot alter control/context/width operands')
  require(not patched.intersection(range(at,at+w)),'overlapping data relocations');patched.update(range(at,at+w))
  require(0<=at and at+w<=len(b),'relocation outside kernel');old=int.from_bytes(b[at:at+w],'little')
  if 'expected' in f:require(old==f['expected'],'relocation source mismatch')
  value=f.get('replacement',old+f.get('add',0));require(0<=value<1<<(8*w),'relocation overflow');b[at:at+w]=value.to_bytes(w,'little')
 q=copy.deepcopy(p);q['kernel'].update(file_offset=0,source_pc=base);q['kernel']['data_relocations']=[];q['kernel'].pop('sha256',None);after=audit_kernel(b,q)
 for key in ['instructions','instruction_sites','width_states','covered_bytes','control','returns','reviewed_context_sites']:require(after[key]==a[key],'relocated control/width structure changed')
 a['relocated_structure_reaudited']=True
 a['modified_bytes']=sum(x!=y for x,y in zip(b,source[k['file_offset']:k['file_offset']+k['bytes']]));return b,a

def dma(c,direction,addr,n):
 for a,v in [(0x2181,addr&255),(0x2182,addr>>8),(0x2183,0),(0x4300,direction),(0x4301,0x80),(0x4302,addr&255),(0x4303,addr>>8),(0x4304,0x40),(0x4305,n&255),(0x4306,n>>8),(0x420b,1)]:c.store(a,v)
def transfer(c,t,to_device):
 if t['method']=='dma':dma(c,0x80 if to_device else 0,t['wram_offset'],t['bytes']);return
 cpu=0x7e0000+t['wram_offset'];dev=(0x003000 if t['region']=='iram' else 0x400000)+t['device_offset'];src,dst=(cpu,dev) if to_device else (dev,cpu)
 width=1 if t['method']=='cpu8' else 2;c.emit(0xe2 if width==1 else 0xc2,0x20)
 for off in range(0,t['bytes'],width):
  if 'value_translation' in t:
   require(not to_device,'translation only applies to outputs');c.imm(0xa9,(t['value_translation']['source_value']>>(8*off))&((1<<(8*width))-1),width)
  else:c.addr(0xaf,src+off,3)
  c.addr(0x8f,dst+off,3)
 c.emit(0xe2,0x20)
def runtime(source,p,captured_code=None):
 admission=admit(source,p);kernel,audit=relocate(source,p,captured_code);a=p['abi'];l=p['layout'];full=a['pass_registers']=='a-x-y-p';dynamic='dynamic_transfer' in p
 if dynamic:
  from dynamic_contract import emit_guard,emit_copy,emit_rejection
 s=Code().emit(0x78,0x18,0xfb,0xd8,0xc2,0x30).imm(0xa2,l['sa1_stack_top'],2).emit(0x9a,0xe2,0x20)
 for addr,v in [(0x222a,255),(0x2227,0x80),(0x2225,0),(0x0202,1)]:s.store(addr,v)
 s.label('request').addr(0xad,0x0200).addr(0xcd,0x0201).branch(0xf0,'request');s.addr(0x8d,0x0203).imm(0xa9,a['worker_dbr']).emit(0x48,0xab,0xc2,0x30).imm(0xa9,a['worker_d'],2).emit(0x5b)
 if full:s.addr(0xae,0x0206).addr(0xac,0x0208).emit(0xe2,0x20).addr(0xad,0x020a).emit(0x48,0xc2,0x20).addr(0xad,0x0204).emit(0x28)
 else:s.emit(0xe2,0x20).addr(0xad,0x020a).emit(0x48,0x28)
 op=0x22 if p['kernel']['return_opcode']==0x6b else 0x20;s.addr(op,l['kernel_iram'],3 if op==0x22 else 2)
 if a['capture_exit']=='dynamic':s.emit(0x08,0xc2,0x30)
 s.addr(0x8d,0x020c).addr(0x8e,0x020e).addr(0x8c,0x0210)
 if a['capture_exit']=='known-m16-x16':s.emit(0x08)
 s.emit(0xe2,0x20,0x68).addr(0x8d,0x0212);s.addr(0xad,0x0203).addr(0x8d,0x0201).imm(0xa9,0x80).addr(0x8f,0x002209,3).addr(0x4c,l['worker_iram']+s.labels['request'])
 worker=s.finish();require(len(worker)<=0x100,'worker too large');image=bytearray([0xea])*l['image_bytes'];image[:len(kernel)]=kernel;image[l['worker_iram']-l['kernel_iram']:l['worker_iram']-l['kernel_iram']+len(worker)]=worker
 c=Code().emit(0x08)
 if a.get('scpu_mailbox_dbr_adapter'):c.emit(0xc2,0x30,0x48,0xe2,0x20).imm(0xa9,0).emit(0x48,0xab,0xc2,0x20,0x68)
 c.base=lorom_pc(l['interface_file_offset'])&65535
 if full:c.emit(0xc2,0x30).addr(0x8d,0x3204).addr(0x8e,0x3206).addr(0x8c,0x3208)
 c.emit(0xe2,0x20,0x68).addr(0x8d,0x320a).emit(0xc2,0x30,0xe2,0x20)
 if dynamic:emit_guard(c,p)
 if 'isolated_job_contract' in p:
  from isolated_job import emit_job_guard
  emit_job_guard(c,p)
 if 'publication' in p:
  from publication_contract import emit_invalidation
  emit_invalidation(c,p)
 if admission['uses_dma0']:
  for i in range(7):c.addr(0xad,0x4300+i).addr(0x8d,0x3220+i)
 for t in p['transfers']['inputs']:transfer(c,t,True)
 for fix in p.get('isolated_job_contract',{}).get('worker_input_fixups',[]):
  c.emit(0xc2,0x20).imm(0xa9,fix['worker_value'],2).addr(0x8d,0x3000+fix['device_offset']).emit(0xe2,0x20)

 c.store(0x2202,0x80).addr(0xee,0x3200);c.label('done').addr(0xad,0x2300).branch(0x10,'done')
 if 'scatter_job_contract' in p:
  from scatter_contract import emit_result_guard
  emit_result_guard(c,p)
 for t in p['transfers']['outputs']:transfer(c,t,False)
 if dynamic:emit_copy(c,False)
 if admission['uses_dma0']:
  for i in range(7):c.addr(0xad,0x3220+i).addr(0x8d,0x4300+i)
 
 if not a['output_d_matches_entry']:c.emit(0xc2,0x20).imm(0xa9,a['exit_d'],2).emit(0x5b)
 c.emit(0xc2,0x30).addr(0xae,0x320e).addr(0xac,0x3210).emit(0xe2,0x20)
 if a.get('scpu_mailbox_dbr_adapter'):
  c.imm(0xa9,a['entry_dbr']).emit(0x48,0xab).addr(0xaf,0x003212,3).emit(0x48,0xc2,0x20).addr(0xaf,0x00320c,3).emit(0x28,0x6b)
 else:c.addr(0xad,0x3212).emit(0x48,0xc2,0x20).addr(0xad,0x320c).emit(0x28,0x6b)
 normal_return=len(c.b)-1
 if dynamic:emit_rejection(c)
 if 'isolated_job_contract' in p or 'scatter_job_contract' in p:
  from isolated_job import emit_job_rejection
  emit_job_rejection(c,p)
 rejected_return=len(c.b)-1 if dynamic or 'isolated_job_contract' in p or 'scatter_job_contract' in p else None
 interface=c.finish();require(len(interface)<0xe00,'interface overlaps image')
 return image,interface,{'admission':admission,'audit':audit,'interface_normal_return_offset':normal_return,'interface_reject_return_offset':rejected_return,'worker_bytes':len(worker),'interface_bytes':len(interface),'input_bytes':sum(t['bytes'] for t in p['transfers']['inputs']),'output_bytes':sum(t['bytes'] for t in p['transfers']['outputs'])}
def install_boot(c,p,resume_pc):
 l=p['layout'];c.emit(0xc2,0x30).imm(0xa2,p['live_boot']['initial_scpu_stack'],2).emit(0x9a).imm(0xa9,0,2).emit(0x5b,0xe2,0x20,0x48,0xab)
 for a,v in [(0x4200,0),(0x420b,0),(0x420c,0),(0x2200,0x20),(0x2201,0),(0x2229,255),(0x2226,0x80),(0x2224,0),(0x3200,0),(0x3201,0),(0x3202,0)]:c.store(a,v)
 src=lorom_pc(l['image_file_offset']);c.emit(0xc2,0x30).imm(0xa9,l['image_bytes']-1,2).imm(0xa2,src&0xffff,2).imm(0xa0,0x3000+l['kernel_iram'],2).emit(0x54,0,src>>16,0xe2,0x20)
 for a,v in [(0x2203,l['worker_iram']&255),(0x2204,l['worker_iram']>>8),(0x2200,0)]:c.store(a,v)
 c.label('ready').addr(0xad,0x3202).imm(0xc9,1).branch(0xd0,'ready')
 if resume_pc is not None:c.addr(0x5c,resume_pc,3)
 return c

def finalize_header(rom,title,bwram_bytes=0x20000,battery=False):
 name=title.encode('ascii');require(len(name)==21,'header title must be exactly 21 ASCII bytes');rom[0x7fc0:0x7fd5]=name
 require(bwram_bytes in [0x2000,0x20000] and isinstance(battery,bool),'unsupported header memory contract');rom[0x7fd5:0x7fd9]=bytes([0x23,0x35 if battery else 0x34,len(rom).bit_length()-11,bwram_bytes.bit_length()-11]);rom[0x7fdc:0x7fe0]=bytes([255,255,0,0]);s=sum(rom)&65535;rom[0x7fdc:0x7fe0]=struct.pack('<HH',s^65535,s);return s

def build_live(source,p,baseline=False):
 require(p.get('source_image_policy','preserve-source')=='preserve-source','extracted source has no live mapper/save adapter')
 require(p.get("integration_status")=="live-hook-validated" and "live_hook" in p,"profile has no admitted live game hook")
 image,interface,info=runtime(source,p);l=p['layout'];boot=p['live_boot'];rom=bytearray(source)+bytearray([255])*(l['output_bytes']-len(source))
 expected=bytes.fromhex(boot['expected_prefix_hex']);off=boot['reset_hook_offset'];require(source[off:off+len(expected)]==expected and len(expected)==4,'reset hook source mismatch')
 # Only an explicitly audited four-instruction native-mode entry is admitted.
 require(expected==bytes([0x18,0xfb,0x78,0xd8]),'live boot prefix has no admitted adapter')
 c=install_boot(Code().emit(*expected),p,boot['resume_pc']);code=c.finish();require(len(code)<0x200,'boot overlaps interface')
 for off,data in [(l['boot_file_offset'],code),(l['interface_file_offset'],interface),(l['image_file_offset'],image)]:rom[off:off+len(data)]=data
 rom[boot['reset_hook_offset']:boot['reset_hook_offset']+4]=bytes([0x5c])+lorom_pc(l['boot_file_offset']).to_bytes(3,'little')
 h=p['live_hook'];off=h['file_offset'];expected=bytes.fromhex(h['expected_hex']);require(source[off:off+len(expected)]==expected and len(expected)==4 and expected[0]==0x22,'call hook source mismatch')
 if not baseline:rom[off:off+4]=bytes([0x22])+lorom_pc(l['interface_file_offset']).to_bytes(3,'little')
 info['checksum']=finalize_header(rom,p['header_title']);info.update(boot_bytes=len(code),output_sha256=hashlib.sha256(rom).hexdigest(),source_sha256=hashlib.sha256(source).hexdigest(),baseline=baseline)
 return rom,info
