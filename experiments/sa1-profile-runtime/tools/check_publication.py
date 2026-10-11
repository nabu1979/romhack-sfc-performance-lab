#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Check the observed original-title interrupt consumers around a live bridge.

The title profile supplies the watched fields. This finite execution cannot
prove that every unobserved indirect DMA descriptor is disjoint.
"""
import json,hashlib,sys,collections
from pathlib import Path

def verify(profile,path):
 p=json.loads(Path(profile).read_text());gate=p['publication']['wram_offset'];out=set()
 for t in p['transfers']['outputs']:out.update(range(t['wram_offset'],t['wram_offset']+t['bytes']))
 jobs={};interrupt_reads=[];all_consumers=collections.Counter();flags=[];last=None
 for sequence,raw in enumerate(Path(path).read_text().splitlines()):
  row=list(map(int,raw.split()));assert len(row)==10;frame,pc,a,v,w,dma,depth,job,active,clock=row;bank=a>>16;lo=a&65535;off=a-0x7e0000 if bank in [0x7e,0x7f] else lo
  if not job:continue
  j=jobs.setdefault(job,{'first_frame':frame,'last_frame':frame,'clear':{},'copy':set(),'copy_values':{},'first_copy':None,'last_clear':None,'foreign_accesses':[],'gated_reads_during_bridge':[],'publications':[],'gate_writes_in_bridge':[]})
  j['last_frame']=frame
  if active:
   if off in [gate,gate+1] and w:
    j['gate_writes_in_bridge'].append([off,v,pc,depth]);j['clear'][off]=v;j['last_clear']=sequence
   if off in out:
    if depth or dma:j['foreign_accesses'].append([pc,off,v,w,dma,depth])
    elif w:
     j['copy'].add(off);j['copy_values'][off]=v
     if j['first_copy'] is None:j['first_copy']=sequence
   if off==gate and not w and depth:j['gated_reads_during_bridge'].append([v,len(j['copy'])])
  if depth and not w:all_consumers[(pc,off,dma)]+=1
  if off==gate and w and not active:j['publications'].append([pc,v])
 boundary_path=Path(str(path).replace('.publication.tsv','.publication-boundaries.tsv'));summary_path=Path(str(path).replace('.publication.tsv','.observer-summary.json'))
 require_metadata=boundary_path.exists() and summary_path.exists()
 boundaries=[list(map(int,l.split())) for l in boundary_path.read_text().splitlines()] if boundary_path.exists() else []
 returned=[row[0] for row in boundaries];run_summary=json.loads(summary_path.read_text()) if summary_path.exists() else {}
 metadata_checks={'boundary_and_summary_present':require_metadata,'unique_returns':len(returned)==len(set(returned)),'job_count_matches':run_summary.get('publication_jobs')==max(jobs,default=0),'only_final_job_may_be_open':set(jobs)-set(returned)==({max(jobs)} if jobs and run_summary.get('final_job_active') else set())}
 summaries=[]
 for job,j in jobs.items():
  # An ending observation window may terminate during a job: report separately.
  complete=out<=j['copy'];returned_here=job in returned;is_tail=job==max(jobs);checks={'word_invalidated_before_return':j['clear']=={gate:0,gate+1:0},'all_42_bytes_copied':complete,'invalidation_precedes_copyback':j['last_clear'] is not None and j['first_copy'] is not None and j['last_clear']<j['first_copy'],'interrupt_consumer_gate_zero':all(v==0 for v,n in j['gated_reads_during_bridge']),'no_interrupt_or_dma_access_to_delayed_outputs':not j['foreign_accesses'],'no_wrapper_republish':all(v==0 and not depth for off,v,pc,depth in j['gate_writes_in_bridge']),'publication_pc_allowlist':all(pc in p['publication']['allowed_publish_pcs'] for pc,v in j['publications'] if v),'constant_copyback_value':not complete or hashlib.sha256(bytes(j['copy_values'][i] for i in sorted(j['copy_values']))).hexdigest()==p['publication']['expected_output_sha256']}
  summaries.append({'job':job,'first_frame':j['first_frame'],'last_frame':j['last_frame'],'complete_copyback':complete,'checks':checks,'returned':returned_here,'only_open_tail':not returned_here and is_tail and run_summary.get('final_job_active',False),'original_publication_observed':any(v for pc,v in j['publications']),'copyback_bytes':len(j['copy']),'copyback_sha256':hashlib.sha256(bytes(j['copy_values'][i] for i in sorted(j['copy_values']))).hexdigest(),'nmi_gate_reads_while_waiting':len(j['gated_reads_during_bridge']),'nmi_gate_reads_during_partial_copy':sum(0<n<len(out) for v,n in j['gated_reads_during_bridge']),'foreign_access_count':len(j['foreign_accesses']),'foreign_access_examples':j['foreign_accesses'][:8],'original_publication_pcs':sorted(set(x[0] for x in j['publications']))})
 complete=[j for j in summaries if j['returned']];failed=[]
 for j in summaries:
  safety=['interrupt_consumer_gate_zero','no_interrupt_or_dma_access_to_delayed_outputs','no_wrapper_republish','publication_pc_allowlist','constant_copyback_value']
  good=all(j['checks'][k] for k in safety)
  if j['returned']:good=good and all(j['checks'].values())
  else:good=good and j['only_open_tail']
  if j['job']<max(jobs):good=good and j['original_publication_observed']
  if not good:failed.append(j)
 return {'passed':bool(complete) and not failed and all(metadata_checks.values()),'metadata_checks':metadata_checks,'observer_summary':run_summary,'jobs_seen':len(jobs),'completed_jobs':len(complete),'partial_final_jobs':len(jobs)-len(complete),'preempted_complete_jobs':sum(j['nmi_gate_reads_while_waiting']>0 for j in complete),'nmi_gate_reads_during_complete_jobs':sum(j['nmi_gate_reads_while_waiting'] for j in complete),'failed_jobs':failed,'jobs':summaries,'watched_output_bytes':len(out),'raw_trace_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'scope':'bounded live execution; watched delayed outputs, flags, OAM region and CPU/DMA/HDMA hooks, not full-scene exhaustive proof'}
if __name__=='__main__':
 r=verify(*sys.argv[1:]);print(json.dumps(r,indent=2));raise SystemExit(0 if r['passed'] else 1)
