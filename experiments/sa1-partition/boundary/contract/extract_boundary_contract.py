#!/usr/bin/env python3
"""Read-only six-frame byte replay from a verified full WRAM anchor.

Raw source bytes, register images, bus values, and ordered paths stay private.
This checks observed byte consistency; it does not execute the game or prove
cross-core, interrupt, or timing equivalence.
"""
import collections, hashlib, json, re
from pathlib import Path

ROOT=Path(__file__).resolve().parent
WORK=ROOT.parents[2]
TRACE=WORK/'sfc-live-contract-20261009/private/6f-wide-A1.json'
ANCHOR=ROOT.parent/'private/anchor-ram.bin'
ANCHOR_LOG=ROOT.parent/'resources/dump-anchor.log'
PATCH_PLAN=WORK/'sfc-sa1-kernel-20261009/address-audit/address-mode-census.json'
P=ROOT/'private'; E=ROOT/'evidence'

def sha(b): return hashlib.sha256(b).hexdigest()
def dump(p,d): p.write_text(json.dumps(d,indent=2)+'\n')
def canon(a):
    b=a>>16; o=a&65535
    if b in (0x7e,0x7f): return a-0x7e0000
    if (b&127)<64 and o<8192: return o
    return None
def system(a): return (a>>16&127)<64 and 0x2000<= (a&65535)<0x6000
def pc(s): return s['regs']['pbr']<<16|s['regs']['pc']
def ppu_pattern(mode): return [(0,),(0,1),(0,0),(0,0,1,1),(0,1,2,3),(0,1,0,1),(0,0),(0,0,1,1)][mode]
def dma_addresses(d):
    lo=d['source']&65535; bank=d['source']&0xff0000
    inc=0 if d['control']&8 else -1 if d['control']&16 else 1
    return [bank|((lo+inc*i)&65535) for i in range(d['bytes'])]

def main():
    tracebytes=TRACE.read_bytes(); doc=json.loads(tracebytes)
    live=doc['candidate_timing_experiment']['candidate_access_observation']['private_live_contract']
    ss=live['steps']; ee=live['events']; dd=live['dma']
    assert live['cpu_only'] and live['instruction_bytes_excluded'] and not live['overflow']
    assert not live['hdma_enabled_observed']
    assert doc['initial_state']['master_clock']==ss[0]['clock']==2294659996
    anchor_log=ANCHOR_LOG.read_text()
    match=re.search(r'pc=([0-9a-f]+):([0-9a-f]+) a=([0-9a-f]+) x=([0-9a-f]+) y=([0-9a-f]+) d=([0-9a-f]+) s=([0-9a-f]+) dbr=([0-9a-f]+) p=([0-9a-f]+) clk=([0-9]+)',anchor_log)
    assert match, 'Missing anchor CPU dump header'
    fields=('pbr','pc','a','x','y','d','s','dbr','p')
    assert all(ss[0]['regs'][k]==int(v,16) for k,v in zip(fields,match.groups()[:9]))
    assert int(match.group(10))==ss[0]['clock']
    anchor=ANCHOR.read_bytes(); assert len(anchor)>=0x20000
    mem=bytearray(anchor[:0x20000]); anchor_wram_sha=sha(mem)
    last_write=[None]*0x20000
    assert all(ss[i]['end_clock']==ss[i+1]['clock'] for i in range(len(ss)-1))
    assert all(ee[i]['step']<=ee[i+1]['step'] for i in range(len(ee)-1))
    assert all(e['kind'] in (0,2) for e in ee)
    no2180=[e for e in ee if system(e['addr']) and e['addr']&65535==0x2180]
    hdma_nonzero=[e for e in ee if e['write'] and system(e['addr']) and e['addr']&65535==0x420c and e['value']]
    assert not no2180 and not hdma_nonzero
    dma_after=collections.defaultdict(list)
    dma_audit=[]
    for di,d in enumerate(dd):
        assert not d['control']&0x80, ('reverse GDMA',di)
        pat=ppu_pattern(d['control']&7)
        targets=[0x2100+((d['b_addr']+pat[i%len(pat)])&255) for i in range(d['bytes'])]
        assert all(0x2100<=a<=0x213f for a in targets), ('non-PPU GDMA target',di)
        assert 0x2180 not in targets
        src=dma_addresses(d)
        assert not any(system(a) and a&65535==0x2180 for a in src)
        dma_audit.append({'index':di,'step':d['step'],'channel':d['channel'],'control':d['control'],'source':f'{d["source"]:06x}','bytes':d['bytes'],'all_source_in_wram':all(canon(a) is not None for a in src),'ppu_target_counts':{f'{a:04x}':n for a,n in sorted(collections.Counter(targets).items())}})
        dma_after[d['after_event_count']].append((di,d,src,targets))
    requested={10520:('first-wide-entry',2294992104),32544:('after-oam-return',2295618420),34589:('before-accepted-nmi',2295681624)}
    checkpoints={}; readcount=collections.Counter(); writecount=collections.Counter(); readaddr=set(); writeaddr=set(); payloads=[]; payload_provenance=[]
    cursor=0
    def capture_dma(count):
        for di,d,src,targets in dma_after.get(count,[]):
            assert ee[count-1]['step']==d['step']
            assert ee[count-1]['write'] and ee[count-1]['addr']&65535==0x420b
            if d['step'] not in (34784,34813): continue
            offsets=[canon(a) for a in src]; assert all(a is not None for a in offsets)
            payload=bytes(mem[a] for a in offsets)
            filename=f'accepted-nmi-step{d["step"]}-ch{d["channel"]}.bin'
            (P/filename).write_bytes(payload)
            wram_filename=f'accepted-nmi-step{d["step"]}-trigger-wram.bin'
            (P/wram_filename).write_bytes(mem)
            versions=[{'payload_index':j,'source_address':src[j],'wram_offset':ad,'last_cpu_write_event':last_write[ad],'last_cpu_write_step':None if last_write[ad] is None else ee[last_write[ad]]['step']} for j,ad in enumerate(offsets)]
            origin_counts=collections.Counter('anchor' if v['last_cpu_write_step'] is None else 'before_wide' if v['last_cpu_write_step']<10520 else 'wide_and_oam' if v['last_cpu_write_step']<32544 else 'post_oam_before_nmi' if v['last_cpu_write_step']<34589 else 'accepted_nmi_prelude' for v in versions)
            row={**dma_audit[di],'after_event_count':count,'payload_sha256':sha(payload),'source_wram_offsets':[min(offsets),max(offsets)],'private_payload_file':filename,'private_wram_at_trigger_file':wram_filename,'wram_at_trigger_sha256':sha(mem),'payload_last_writer_phase_byte_counts':dict(origin_counts)}
            payloads.append(row)
            payload_provenance.append({'step':d['step'],'channel':d['channel'],'versions':versions})
    capture_dma(0)
    for si,s in enumerate(ss):
        if si in requested:
            name,clock=requested[si];assert s['clock']==clock
            filename=name+'-wram.bin';(P/filename).write_bytes(mem)
            checkpoints[name]={'step':si,'clock':clock,'wram_bytes':len(mem),'wram_sha256':sha(mem),'private_wram_file':filename,'regs':s['regs'],'above_sp_through_1dff':list(enumerate(mem[s['regs']['s']+1:0x1e00],start=s['regs']['s']+1)),'stack_above_1df2_through_1dff':list(enumerate(mem[0x1df3:0x1e00],start=0x1df3))}
        while cursor<len(ee) and ee[cursor]['step']==si:
            e=ee[cursor]; ad=canon(e['addr'])
            if ad is not None:
                kind='stack' if e['kind']==2 else 'data'
                if e['write']:
                    mem[ad]=e['value'];last_write[ad]=cursor;writecount[kind]+=1;writeaddr.add(ad)
                else:
                    if mem[ad]!=e['value']:
                        bad={'event_index':cursor,'step':si,'clock':s['clock'],'address':e['addr'],'canonical_wram_offset':ad,'kind':kind,'reconstructed':mem[ad],'observed':e['value']}
                        dump(P/'reconstruction-failure.json',bad)
                        raise AssertionError(f'WRAM read reconstruction failed at step {si}, event {cursor}; private details saved')
                    readcount[kind]+=1;readaddr.add(ad)
            cursor+=1;capture_dma(cursor)
    assert cursor==len(ee) and len(checkpoints)==3 and len(payloads)==3
    assert sorted((d['step'],d['bytes']) for d in payloads)==[(34784,512),(34784,544),(34813,56)]
    # Keep the entire original continuation and its boundary register images.
    start,end=32544,34925
    plan=json.loads(PATCH_PLAN.read_text())['generator_site_metadata']['sites']
    relocated={int(x['pc'],16) for x in plan};math={0x2815f,0x28166}
    assert len(plan)==len(relocated)==83
    patched=relocated|math
    continuation_pcs={pc(s) for s in ss[start:end] if s['opcode'] is not None}
    overlap=patched&continuation_pcs;assert not overlap
    stz=32721; assert ss[stz]['opcode']==0x64
    assert any(e['step']==stz and e['write'] and canon(e['addr'])==0x3c and e['value']==0 for e in ee)
    rti=[i for i in range(stz,end) if ss[i]['opcode']==0x40]
    dispatch=[i for i in range(start,end) if ss[i]['event'] in (1,2)]
    assert len(rti)>=1 and rti[0]+1<34589
    assert ss[rti[0]+1]['regs']['pc']==0x81c7
    assert dispatch==[34589]
    assert ss[34590]['regs']['pc']==0x8223 and ss[34924]['regs']['pc']==0x829e
    assert ss[34924]['opcode']==0x22
    ranges=[('post_oam_through_busy_clear',start,stz+1),('restore_and_rti',stz+1,rti[0]+1),('main_until_accepted_nmi',rti[0]+1,34589),('accepted_nmi_dispatch',34589,34590),('accepted_nmi_prelude_until_next_wide_call',34590,34924),('next_wide_caller_jsl',34924,34925)]
    sections=[]
    for name,a,b in ranges:
        selected=[{'step':i,**ss[i]} for i in range(a,b)]
        ev=[{'event_index':i,**e} for i,e in enumerate(ee) if a<=e['step']<b]
        sections.append({'name':name,'start_step':a,'end_step_exclusive':b,'start_clock':ss[a]['clock'],'end_clock':ss[b]['clock'],'entry_regs':ss[a]['regs'],'exit_regs':ss[b]['regs'],'cpu_master_cycles':sum(s['end_clock']-s['clock']-s['dma_cycles'] for s in ss[a:b]),'dma_master_cycles':sum(s['dma_cycles'] for s in ss[a:b]),'ordered_opcode_pcs':[pc(s) for s in ss[a:b] if s['opcode'] is not None],'steps':selected,'events':ev})
    mmio_reads=[{'event_index':i,**e,'pc':pc(ss[e['step']])} for i,e in enumerate(ee) if start<=e['step']<end and not e['write'] and system(e['addr'])]
    allowed={0x4210,0x4212,*range(0x4218,0x4220)}
    assert all(e['addr']&65535 in allowed for e in mmio_reads)
    histogram={f'{a:04x}':dict(sorted(collections.Counter(e['value'] for e in mmio_reads if e['addr']&65535==a).items())) for a in sorted({e['addr']&65535 for e in mmio_reads})}
    private={'schema_version':1,'scope':'Original observed post-OAM CPU continuation through next accepted NMI and immediately before second wide entry. Byte reconstruction only.','checkpoints':checkpoints,'sections':sections,'mmio_reads':mmio_reads,'mmio_byte_histograms':histogram,'gdma_payloads':payloads,'gdma_payload_source_versions':payload_provenance,'source_movie_inputs':{'port1_constant':0x8000,'port2_constant':0,'source':'Parent-provided verified source movie description; not independently decoded here.'},'final_trace_regs':live['final_regs']}
    dump(P/'boundary-contract.json',private)
    summary={'schema_version':1,'all_recorded_wram_reads_match_anchor_plus_cpu_writes':True,'full_trace_steps':len(ss),'full_trace_cpu_events':len(ee),'wram_read_events':dict(readcount),'wram_write_events':dict(writecount),'wram_unique_read_bytes':len(readaddr),'wram_unique_written_bytes':len(writeaddr),'instruction_fetch_excluded':True,'hdma_enabled_observed':False,'nonzero_hdma_enable_writes':0,'cpu_wram_port_2180_accesses':0,'all_gdma_forward_a_to_ppu':True,'gdma_transfers':len(dd),'gdma_bytes':sum(d['bytes'] for d in dd),'gdma_audit':dma_audit,'gdma_wram_port_2180_accesses':0,'source_sha256':{'trace':sha(tracebytes),'anchor_dump':sha(anchor),'anchor_wram_first_131072_bytes':anchor_wram_sha,'patch_plan':sha(PATCH_PLAN.read_bytes())},'checkpoints':{k:{x:y for x,y in v.items() if x not in ('regs','above_sp_through_1dff','stack_above_1df2_through_1dff','private_wram_file')} for k,v in checkpoints.items()},'continuation':{'start_step':start,'end_step_exclusive':end,'original_busy_clear_step':stz,'original_first_rti_step':rti[0],'return_to_main_step':rti[0]+1,'accepted_nmi_dispatch_step':34589,'next_wide_caller_step':34924,'next_wide_entry_step':34925,'relocation_sites':len(relocated),'math_patched_sites':len(math),'patched_pc_overlap_count':len(overlap),'sections':[{k:v for k,v in s.items() if k not in ('entry_regs','exit_regs','ordered_opcode_pcs','steps','events')}|{'opcode_count':len(s['ordered_opcode_pcs']),'cpu_data_stack_events':len(s['events'])} for s in sections]},'mmio_read_counts':{f'{a:04x}':sum(e['addr']&65535==a for e in mmio_reads) for a in sorted({e['addr']&65535 for e in mmio_reads})},'accepted_nmi_gdma_payloads':[{k:v for k,v in x.items() if k!='private_payload_file'} for x in payloads],'private_contract_sha256':sha((P/'boundary-contract.json').read_bytes()),'raw_bytes_or_rom_published':False,'limitations':['Observed data/stack read consistency, not independent CPU replay.','Instruction and operand fetches are absent from the trace.','CPU MMIO read byte values are captured privately; restoring a complete peripheral state is not inferred.','Movie input values are supplied by the parent; no second movie decode in this analysis.','No emulator execution or timing-equivalence claim.']}
    for row in summary['accepted_nmi_gdma_payloads']:row.pop('private_wram_at_trigger_file',None)
    summary['extraction_script_sha256']=sha(Path(__file__).read_bytes())
    summary['source_sha256']['anchor_dump_log']=sha(ANCHOR_LOG.read_bytes())
    summary['anchor_dump_clock_and_all_nine_logged_register_fields_match_trace']=True
    dump(E/'boundary-contract-summary.json',summary)
    print(json.dumps({k:summary[k] for k in ('all_recorded_wram_reads_match_anchor_plus_cpu_writes','full_trace_steps','full_trace_cpu_events','wram_read_events','wram_write_events','checkpoints','continuation','mmio_read_counts','accepted_nmi_gdma_payloads')},indent=2))

if __name__=='__main__':main()
