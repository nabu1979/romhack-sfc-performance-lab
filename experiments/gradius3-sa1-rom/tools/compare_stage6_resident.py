# SPDX-License-Identifier: GPL-3.0-only
#!/usr/bin/env python3
"""Finite-fixture validation. Python 3 + numpy. No emulator/ROM execution.
Usage: compare.py PRIVATE_DIR [--candidate resident-v9] [--out result.json]
Normalizes only declared pointer BANK bytes and validated type-0 DMA banks.
Audio workspace is compared separately, never described as byte-equivalent.
"""
import argparse,csv,hashlib,json,sys
from pathlib import Path
import numpy as np
SIZE=131072
POINTERS=(0x1a05,0x1a45,0x1a62,0x1f05)
DMA=(0x2808,0x2813,0x281e,0x2829,0x2834)
PAYLOAD_SHA='f55b07ea103f7c7c3f1c4bd459efc7bf95d13784a56778487940e8bd782d6f3e'
def require(ok,msg):
 if not ok: raise ValueError(msg)
def rows(p,s):
 with Path(str(p)+s).open() as f:return list(csv.reader(f))
def load(p):
 e=rows(p,'.events.csv'); ids={k:[int(r[0]) for r in e if r[1]==k] for k in ['entry','complete']}
 for k,v in ids.items():require(v==list(range(1,len(v)+1)),f'{p}: noncontiguous {k}')
 require(len(ids['entry']) in (len(ids['complete']),len(ids['complete'])+1), 'unbalanced boundaries')
 out={'events':e,'count':len(ids['complete'])}
 for kind,event in [('entries','entry'),('exits','complete')]:
  data=np.fromfile(str(p)+'.'+kind,dtype=np.uint8)
  require(data.size==len(ids[event])*SIZE,f'{kind}: record/boundary mismatch')
  out[kind]=data.reshape(-1,SIZE)
 costs=rows(p,'.costs.csv')[1:]
 require([int(r[0]) for r in costs]==ids['complete'],'cost/completion mismatch')
 # A completion must occur after its own entry, with no double-start.
 active=None
 for r in e:
  if r[1]=='entry':require(active is None,'overlapping dispatch');active=int(r[0])
  elif r[1]=='complete':require(active==int(r[0]),'completion without matching entry');active=None
 return out

def normalized(a,b):
 b=b.copy(); changed={}
 for i in POINTERS+DMA:
  ok=(a[:,i]==0x7e)&(b[:,i]==0x40)|(a[:,i]==0x7f)&(b[:,i]==0x41)
  if i in DMA:
   # Finite dirty-field schema includes stale records, but every record must
   # still be type 0 in BOTH states; never normalize arbitrary byte patterns.
   ok &= (a[:,i-7]==0)&(b[:,i-7]==0)
  changed[f'{i:04x}']=int(ok.sum());b[ok,i]=a[ok,i]
 return b,changed

def state_compare(a,b,n,audio_proven=False):
 require(n>0 and len(a)>=n and len(b)>=n,'insufficient completed prefix')
 a=a[:n];b,changes=normalized(a,b[:n]);d=a!=b
 stack=int(d[:,0x1d00:0x1e00].sum());d[:,0x1d00:0x1e00]=False
 audio=np.zeros(SIZE,dtype=bool);audio[0x1f00:0x1f32]=True;audio[0x3800:0x3c00]=True;audio[0x1f05]=False
 audio_count=int(d[:,audio].sum())
 if audio_proven:d[:,audio]=False
 bad=np.flatnonzero(d.any(axis=0))
 return {'pass':not bool(d.any()),'records':n,'stack_difference_bytes_excluded':stack,'typed_bank_normalizations':changes,'audio_workspace_difference_bytes':audio_count,'audio_workspace_excluded_with_separate_evidence':audio_proven,'unexpected_difference_bytes':int(d.sum()),'unexpected_addresses':[f'{x:04x}' for x in bad[:32]]}

def audio_check(a,b,scene):
 aa,bb=rows(a,'.audio-transfer.csv'),rows(b,'.audio-transfer.csv')
 if scene=='opening':
  require(not aa and not bb,'unexpected opening audio job')
  require(Path(str(a)+'.audio-completions.bin').stat().st_size==0 and Path(str(b)+'.audio-completions.bin').stat().st_size==0,'unexpected opening completion')
  return {'pass':True,'jobs':0,'workspace_exclusion_authorized':False}
 req=[[r for r in rr if r[0]=='99c2'] for rr in (aa,bb)]
 require(all(len(x)==1 for x in req),'expected exactly one dense audio job')
 require(all(int(x[0][1])==177 and int(x[0][6])==35392 for x in req),'request mismatch')
 streams=[[(r[0],int(r[3]),int(r[4])) for r in rr if r[0] in ('9a7a','9a9f')] for rr in (aa,bb)]
 require(streams[0]==streams[1] and len(streams[0])==646,'ACK/control stream mismatch')
 payload=bytes(int(r[4])&255 for r in aa if r[0]=='9a9f')
 require(len(payload)==641 and hashlib.sha256(payload).hexdigest()==PAYLOAD_SHA,'payload mismatch')
 controls=[int(r[4]) for r in aa if r[0]=='9a7a']
 require(len(controls)>=4 and ((controls[2]&255)|((controls[3]&255)<<8))==15360,'audio destination mismatch')
 completion=[]
 for p,rr in [(a,aa),(b,bb)]:
  done=[r for r in rr if r[0] in ('9a41','9a62')]
  require(len(done)==1 and done[0][0]=='9a41','missing/aborted/duplicate completion')
  apu=Path(str(p)+'.audio-completions.bin').read_bytes()
  require(len(apu)==65536 and apu[15360:15360+641]==payload,'APURAM payload mismatch')
  completion.append({'update':int(done[0][1]),'nmi':int(done[0][2])})
 return {'pass':True,'jobs':1,'request_update':177,'request_pointer':35392,'ack_control_events':646,'payload_bytes':641,'payload_sha256':PAYLOAD_SHA,'apuram_destination':15360,'completions':completion,'completion_beyond_prefix_included':completion[1]['update']>280,'workspace_exclusion_authorized':True,'limitation':'Payload/completion equivalence, not equal audio timing or byte-identical async workspace.'}

def passes(events,n):
 out=[]
 for r in events:
  if r[1] in ('scpu-pass','sa1-pass') and int(r[0])<=n:
   pc=int(r[2],16);require(pc in (0xbc83,0xbc89,0xf421,0x20bc83,0x20bc89,0x20f421),'unexpected pass PC')
   out.append((int(r[0]),pc&0xffff,*map(int,r[3:])))
 require(len(out)>n,'missing pass coverage')
 return out

def guard_review(p,require_context):
 g=json.loads(Path(str(p)+'.guards.json').read_text())
 context_file=Path(str(p)+'.bad-contexts.csv')
 contexts=list(csv.reader(context_file.read_text().splitlines())) if context_file.exists() else None
 resource_file=p.parent.parent/'results'/(p.name+'.resources.json')
 process=json.loads(resource_file.read_text()) if resource_file.exists() else {}
 context_available=g.get('evaluated') is True or contexts is not None
 context_ok=(g.get('context_bad_sites',0)==0 and not contexts and g.get('evaluated') is not False)
 g['context_evidence_available']=context_available
 g['context_rows']=contexts
 g['process_returncode']=process.get('returncode')
 g['review_pass']=(all(g.get(k)==0 for k in ('abi_bad','dma_bad','sa1_entry_bad','scope_bad','hdma_bad')) and not g.get('unknown_cpu') and not g.get('unknown_sa1') and g.get('abi_checks',0)>=280 and g.get('dma_checks',0)>=280 and process.get('returncode')==0 and process.get('timed_out') is False and context_ok and (context_available or not require_context))
 return g

def compare(root,scene,base,candidate):
 pa=root/f'{scene}-{base}';pb=root/f'{scene}-{candidate}';a,b=load(pa),load(pb);audio=audio_check(pa,pb,scene)
 common=min(a['count'],b['count']);require(common>=280,'insufficient completed-prefix count')
 result={'scene':scene,'baseline':pa.name,'candidate':pb.name,'completed_counts':[a['count'],b['count']],'audio':audio,'prefixes':[]}
 for n in sorted(set((280,common))):
  x,y=passes(a['events'],n),passes(b['events'],n)
  r={'updates':n,'ordered_pass_events_equal':x==y,'pass_events':[len(x),len(y)]}
  for kind in ('entries','exits'):r[kind]=state_compare(a[kind],b[kind],n,audio['workspace_exclusion_authorized'])
  r['pass']=r['ordered_pass_events_equal'] and r['entries']['pass'] and r['exits']['pass'];result['prefixes'].append(r)
 result['guards']={}
 for label,p in [('baseline',pa),('candidate',pb)]:
  result['guards'][label]=guard_review(p,label=='candidate')
 result['state_and_work_pass']=all(r['pass'] for r in result['prefixes'])
 result['all_guards_pass']=all(g['review_pass'] for g in result['guards'].values())
 result['evidence_sha256']={p.name+s:hashlib.sha256(Path(str(p)+s).read_bytes()).hexdigest() for p in (pa,pb) for s in ('.entries','.exits','.events.csv','.audio-transfer.csv','.audio-completions.bin','.guards.json')}
 for p in (pa,pb):
  for q in [Path(str(p)+'.bad-contexts.csv'),p.parent.parent/'results'/(p.name+'.resources.json')]:
   if q.exists():result['evidence_sha256'][q.name]=hashlib.sha256(q.read_bytes()).hexdigest()
 return result

def main():
 ap=argparse.ArgumentParser();ap.add_argument('private',type=Path);ap.add_argument('--base',default='base-v7');ap.add_argument('--candidate',default='resident-v9');ap.add_argument('--out',type=Path,required=True);args=ap.parse_args()
 result={'schema':1,'scope':'Two finite fixtures; completed-update canonical-state and observed pass-event comparison. No cold-boot/general-game, audio-timing or whole-call-graph equivalence claim.','dependencies':['Python 3','numpy'],'scenes':[compare(args.private,s,args.base,args.candidate) for s in ('opening','dense')]}
 result['state_and_work_pass']=all(s['state_and_work_pass'] for s in result['scenes']);result['all_guards_pass']=all(s['all_guards_pass'] for s in result['scenes']);args.out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:result[k] for k in ('state_and_work_pass','all_guards_pass')}))
 if not (result['state_and_work_pass'] and result['all_guards_pass']):raise SystemExit(1)
if __name__=='__main__':main()

