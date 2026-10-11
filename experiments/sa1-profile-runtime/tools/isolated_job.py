#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite captured-job ABI: exact pointers, I-RAM windows, no live admission.
Profiles carry title data. This is not a proof for unobserved pointer values.
"""
from core import require

def validate_job(p):
 j=p['isolated_job_contract'];require(j.get('kind')=='indexed-two-window-transform-v1','unknown reviewed job class');require(j.get('window_bytes') in range(2,0x101,2),'word window extent unsupported');require(len(j.get('worker_input_fixups',[]))==2,'two guarded pointer fixups are mandatory');
 require({'kind':'word-equals','offset':j['zero_index_offset'],'value':0} in j['guards'],'index-zero guard is mandatory');require({'kind':'byte-equals','offset':j['publication_gate'],'value':0} in j['guards'],'publication gate guard is mandatory');require({'kind':'word-range','offset':j['comparison_word'],'minimum':0,'maximum':31} in j['guards'],'comparison bound is mandatory');require(p['source_image_policy']=='isolated-captured-job' and p['integration_status']=='isolated-kernel-only','captured job is not a live adapter')
 require(p['kernel']['origin']=='captured-wram' and p['kernel']['return_opcode']==0x60 and j.get('rts_root') and j.get('internal_jsr_rts'),'captured job return/provenance unsupported')
 require(p['abi']['output_d_matches_entry'] is True,'closed job preserves D')
 require(p['abi']['entry_dbr']==0x7e,'source indirect window requires WRAM bank 7E')
 require(p['abi']['worker_d']==p['abi']['entry_d']==0 and p['abi']['worker_dbr']==0 and p['abi'].get('scpu_mailbox_dbr_adapter'),'captured job needs explicit D0/DBR0 adapter')
 require(p['kernel']['entry_mx']==p['abi']['exit_mx']==[False,False],'captured job endpoint widths unsupported')
 require(p['abi']['capture_exit']=='dynamic' and p['abi']['pass_registers']=='a-x-y-p','captured job needs full dynamic ABI')
 require(all(t['region']=='iram' and t['method']=='cpu16' for d in ['inputs','outputs'] for t in p['transfers'][d]),'captured job cannot borrow persistent BW-RAM')
 mapping={};reverse={}
 for direction in ['inputs','outputs']:
  for t in p['transfers'][direction]:
   for i in range(t['bytes']):
    d,w=t['device_offset']+i,t['wram_offset']+i;require(d not in mapping or mapping[d]==w,'conflicting device transfer');require(w not in reverse or reverse[w]==d,'conflicting WRAM transfer');mapping[d]=w;reverse[w]=d
 incoming={t['device_offset']+i:t['wram_offset']+i for t in p['transfers']['inputs'] for i in range(t['bytes'])}
 require(all(incoming.get(offset+i)==offset+i for offset in [j['zero_index_offset'],j['comparison_word']] for i in range(2)),'guarded scalar input lacks its direct-page transfer')
 wram_out={t['wram_offset']+i for t in p['transfers']['outputs'] for i in range(t['bytes'])};require(j['publication_gate'] not in wram_out,'publication gate is caller-owned');stack=p['live_boot']['initial_scpu_stack'];require(0x100<=stack<=0x1fff,'fixture CPU stack must be native low WRAM');reserved=set(range(stack-63,stack+1));code=set(range(p['kernel']['file_offset'],p['kernel']['file_offset']+p['kernel']['bytes']));require(not wram_out&(reserved|code),'output overlaps captured code or fixture return stack');require(not set(reverse)&reserved,'transfer overlaps fixture CPU stack')
 out={t['device_offset']+i for t in p['transfers']['outputs'] for i in range(t['bytes'])};fixsets=set()
 for f in j['worker_input_fixups']:
  require(set(f)=={'device_offset','source_wram_offset','source_value','worker_value','bytes'},'unknown fixup metadata')
  require(f['bytes']==2 and 0<=f['source_value']<=65535,'fixup width/value unsupported');d=f['device_offset'];w=f['source_wram_offset'];n=j['window_bytes'];require(d==w,'direct pointer storage must preserve DP identity')
  require(0<n<=0x100 and 0x280<=f['worker_value'] and f['worker_value']+n<=0x400,'window outside private I-RAM')
  require(all(incoming.get(d+i)==w+i and d+i not in out and d+i not in fixsets for i in range(2)),'pointer fixup lacks exclusive input ownership');fixsets.update([d,d+1])
  require(all(incoming.get(f['worker_value']+i)==f['source_value']+i for i in range(n)),'window transfer does not match guarded pointer')
  require({'kind':'word-equals','offset':w,'value':f['source_value']} in j['guards'],'pointer has no pre-dispatch guard')
 for g in j['guards']:
  require(g['kind'] in ['word-equals','byte-equals','word-range'],'unsupported guard');require(0<=g['offset']<0x1ffff,'guard out of WRAM')
  if g['kind']=='word-range':require(0<=g['minimum']<=g['maximum']<=65534,'guard range out of bounds')
  else:require(0<=g['value']<(256 if g['kind']=='byte-equals' else 65536),'guard value out of bounds')

def emit_job_guard(c,p):
 c.emit(0xc2,0x20).addr(0x9c,0x321a)
 for i,g in enumerate(p['isolated_job_contract']['guards']):
  c.emit(0xe2 if g['kind']=='byte-equals' else 0xc2,0x20).addr(0xaf,0x7e0000+g['offset'],3)
  if g['kind']=='word-range':
   c.imm(0xc9,g['minimum'],2).branch(0xb0,f'job_low_{i}').jump('guard_fail').label(f'job_low_{i}').imm(0xc9,g['maximum']+1,2).branch(0x90,f'job_ok_{i}').jump('guard_fail').label(f'job_ok_{i}')
  else:c.imm(0xc9,g['value'],1 if g['kind']=='byte-equals' else 2).branch(0xf0,f'job_ok_{i}').jump('guard_fail').label(f'job_ok_{i}')
 c.emit(0xe2,0x20)

def emit_job_rejection(c,p):
 c.label('guard_fail').emit(0xc2,0x30).imm(0xa9,1,2).addr(0x8d,0x321a).addr(0xae,0x3206).addr(0xac,0x3208).emit(0xe2,0x20).imm(0xa9,p['abi']['entry_dbr']).emit(0x48,0xab).addr(0xaf,0x00320a,3).emit(0x48,0xc2,0x20).addr(0xaf,0x003204,3).emit(0x28,0x6b)


def validate_job_kernel(source,p,audit):
 """Closed indexed-loop shape; no title IDs, PCs or palette addresses here."""
 if 'isolated_job_contract' not in p:return
 j=p['isolated_job_contract'];k=p['kernel'];b=source[k['file_offset']:k['file_offset']+k['bytes']];fix=j['worker_input_fixups'];n=j['window_bytes']//2
 # Root initializes Y from a guarded-zero word, traverses exactly n words,
 # calls one forward-only helper, and never materializes either moved pointer.
 require(b[0]==0xa2 and int.from_bytes(b[1:3],'little')==n and b[3:5]==bytes([0xa4,j['zero_index_offset']]),'unproved index/loop initialization')
 require(b[5:7]==bytes([0xb1,fix[0]['device_offset']]) and b[9:11]==bytes([0xb1,fix[1]['device_offset']]) and b[18:20]==bytes([0x91,fix[0]['device_offset']]),'indexed memory does not use the two declared pointers')
 require(b[7]==b[11]==0x85 and b[13]==0x20 and b[16]==0xa5 and b[17]==b[8] and b[20:26]==bytes([0xc8,0xc8,0xca,0xd0,0xec,0x60]),'unsupported bounded root shape')
 require(len(audit['control'])==1 and audit['control'][0]=={'offset':13,'operand_width':2,'target_offset':26,'opcode':0x20},'unreviewed internal call graph')
 require(sorted(audit['returns'])==[(25,0x60),(len(b)-1,0x60)],'unexpected helper/root return')
 allowed={0xa5,0x85,0x29,0x38,0xe5,0xf0,0x90,0xc5,0xe6,0x80,0xc6,0x0a,0xeb,0x18,0x69,0xe9,0xe2,0x4a,0xc2,0x05,0x60}
 inputs={t['device_offset']+i for t in p['transfers']['inputs'] for i in range(t['bytes'])};outputs={t['device_offset']+i for t in p['transfers']['outputs'] for i in range(t['bytes'])}
 write_bytes=set(range(b[8],b[8]+2))|set(range(b[12],b[12]+2))
 require(write_bytes<=outputs,'root scratch write outside declared output')
 first=set(range(fix[0]['worker_value'],fix[0]['worker_value']+j['window_bytes']));require(first<=outputs,'first window output is missing')
 # Every admitted helper edge is forward. Propagate definite initialization
 # separately per M width and intersect states at joins before reading them.
 instructions={i['offset']:i for i in audit['instructions']};states={(26,False):inputs|write_bytes};pointer_bytes={f['device_offset']+i for f in fix for i in range(2)}
 identity={t['device_offset']+i:t['wram_offset']+i for direction in ['inputs','outputs'] for t in p['transfers'][direction] for i in range(t['bytes'])}
 require(all(identity.get(i)==i for i in write_bytes),'root scratch must preserve direct-page identity')
 all_writes=set(write_bytes)
 def propagate(off,m,initialized):
  require(off in instructions and off>=26,'helper leaves audited instruction boundary')
  key=(off,m);states[key]=states[key]&initialized if key in states else set(initialized)
 for off in sorted(i for i in instructions if i>=26):
  ins=instructions[off];op=ins['opcode'];size=ins['bytes'];require(op in allowed,'helper has unadmitted memory/context/index operation')
  for m in [False,True]:
   if (off,m) not in states:continue
   initialized=set(states[(off,m)]);next_m=m
   if op in [0xa5,0x85,0xe5,0xc5,0xe6,0xc6,0x05]:
    addr=b[off+1];access=set(range(addr,addr+(1 if m else 2)));writes=op in [0x85,0xe6,0xc6];reads=op!=0x85
    require(all(identity.get(i)==i for i in access),'helper direct-page mapping must preserve identity')
    if reads:
     require(not access&pointer_bytes,'helper must not materialize translated pointer')
     require(access<=initialized,'helper read before definite initialization')
    if writes:
     require(access<=outputs,'helper write outside declared output');initialized|=access;all_writes|=access
    if op==0xc5:require(addr==j['comparison_word'],'undeclared comparison input')
   if op==0xc2 and b[off+1]&0x20:next_m=False
   if op==0xe2 and b[off+1]&0x20:next_m=True
   if op in [0xf0,0x90,0x80]:
    target=off+2+int.from_bytes(b[off+1:off+2],'little',signed=True);require(off<target<len(b),'helper has unbounded/backward branch');propagate(target,next_m,initialized)
    if op==0x80:continue
   if op!=0x60:propagate(off+size,next_m,initialized)
   else:require(outputs-first<=initialized,'output not definitely initialized at helper return')
 require(all_writes|first==outputs,'declared output has no audited write')
 require(all(f['device_offset'] not in outputs and f['device_offset']+1 not in outputs for f in fix),'helper could publish translated pointer')
