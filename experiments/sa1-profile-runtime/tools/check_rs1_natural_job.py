# SPDX-License-Identifier: GPL-3.0-only
"""Read-only trace/data audit; no emulation or ROM-code execution."""
from pathlib import Path
import json,collections,hashlib,statistics,argparse
p=argparse.ArgumentParser();p.add_argument("--prefix",required=True);p.add_argument("--rom",required=True);p.add_argument("--out",required=True);args=p.parse_args()
prefix=Path(args.prefix)
def path(s):return Path(str(prefix)+s)
def load(s):return json.loads(path(s).read_text())
def off(a):
 b=a>>16;l=a&65535
 if b in (0x7e,0x7f):return a-0x7e0000
 if (b&0x7f)<0x40 and l<0x2000:return l
 return None
def h(b):return hashlib.sha256(b).hexdigest()
def putw(b,a,v):b[a:a+2]=(v&65535).to_bytes(2,'little')
def word(b,a):return int.from_bytes(b[a:a+2],'little')
rom=Path(args.rom).read_bytes()
assert h(rom)=='c4f6339bc8ca41874cfb2922018da5ff695e9208e00c94e3abfdd7907fa04c8b'
def readrom(a):return rom[(a>>16)*0x8000+(a&0x7fff)]
steps=[word(rom,0x1b04d+2*i) for i in range(5)]
counts=[word(rom,0x1b043+2*i) for i in range(5)]
assert steps==[5,4,3,2,1] and counts==[24,24,16,8,8] and word(rom,0x1b041)==64
dp=set(range(0x121c,0x1224))|set(range(0x1225,0x1227))|set(range(0x1228,0x122a))|set(range(0x122b,0x122e))
scatter={0x10308+4*i+j for i in range(80) for j in range(2)}
positions=set(range(0x12b50,0x12b5a));samples=[]
for case in range(4):
 d=load(f'.case{case}.json');fr=load(f'.case{case}.frames.json');a=path(f'.case{case}.input').read_bytes();b=path(f'.case{case}.output').read_bytes();expect=bytearray(a)
 pin=[word(a,0x12b50+2*i) for i in range(5)];pout=[(x+y)&65535 for x,y in zip(pin,steps)]
 vals=[v for n,v in zip(counts,pout) for _ in range(n)]
 for i,v in enumerate(pout):putw(expect,0x12b50+2*i,v)
 for i,v in enumerate(vals):putw(expect,0x10308+4*i,v)
 for at,v in [(0x121c,0xb04d),(0x121f,0xb057),(0x1222,pout[-1]),(0x1225,0),(0x1228,0),(0x122b,0x2b50)]:putw(expect,at,v)
 expect[0x121e]=expect[0x1221]=3;expect[0x122d]=127
 s=d['entry'][3];expect[s]=0x88;expect[s-1]=1
 assert len(a)==len(b)==0x20000
 bus=[list(map(int,l.split())) for l in path(f'.case{case}.bus.tsv').read_text().splitlines()]
 writes={off(r[1]) for r in bus if r[3]};expected_writes=dp|scatter|positions|{s,s-1}
 noncode_rom=[r for r in bus if not r[3] and off(r[1]) is None and not 0x0387c6<=r[1]<0x038824]
 rom_table_check=all(0x03b041<=r[1]<0x03b057 and r[2]==readrom(r[1]) for r in noncode_rom)
 data_reads={off(r[1]) for r in bus if not r[3] and off(r[1]) is not None};unexpected_reads=data_reads-(dp|positions|set(range(s-1,s+3)))
 trace=d['trace'];expected_exit=[pout[-1],0x240,10,s+2,0x1200,0x22,0,0]
 checks={'full_128KiB_snapshot_model':bytes(expect)==b,'exact_unique_write_set':writes==expected_writes,'rom_table_exact_22B':rom_table_check and {r[1] for r in noncode_rom}==set(range(0x03b041,0x03b057)),'no_other_ram_reads':not unexpected_reads,'entry_native_M8_X16_binary_D1200_DBR0':d['entry'][4]==0x1200 and d['entry'][5]&0x38==0x20 and d['entry'][6:]==[0,0],'exit_ABI_exact':d['exit']==expected_exit,'return_pc':d['return_pc']==0x03804d,'instruction_count_749':len(trace)==749,'helper_count_5':trace.count(0x038813)==5,'store_count_80':trace.count(0x038817)==80,'root_RTS_last':trace[-1]==0x038812,'no_frame_crossing':fr['entry_frame']==fr['exit_frame'],'gate_unchanged_zero':a[0x1205]==b[0x1205]==0,'scatter_holes_preserved':all(a[o]==b[o] for o in set(range(0x10308,0x10448))-scatter)}
 samples.append({'case':case,'frame':fr['entry_frame'],'cycles':d['cycles'],'input_position_words':pin,'output_position_words':pout,'trace_instruction_sites':len(set(trace)),'rom_table_reads':len(noncode_rom),'unique_written_bytes':len(writes),'changed_snapshot_bytes':sum(x!=y for x,y in zip(a,b)),'input_sha256':h(a),'output_sha256':h(b),'checks':checks,'model_mismatch_count':sum(x!=y for x,y in zip(expect,b))})
 assert all(checks.values()),samples[-1]
bounds=[list(map(int,l.split())) for l in path('.publication-boundaries.tsv').read_text().splitlines()]
summary=load('.observer-summary.json')
abi_checks=[]
for row in bounds:
 assert len(row)==20
 j,frame=row[:2];ent=row[2:10];ex=row[10:18]
 abi_checks.append(ent[3:5]==[0x1f1b,0x1200] and ent[5]&0x38==0x20 and ent[6:]==[0,0] and ex==[j,0x240,10,0x1f1d,0x1200,0x22,0,0] and row[18:]==[0x03804d,0x03804d])
rows=[list(map(int,l.split())) for l in path('.publication.tsv').read_text().splitlines()]
assert all(len(r)==10 for r in rows)
jobs=collections.defaultdict(list)
for r in rows:
 if r[7]:jobs[r[7]].append(r)
foreign=[];gate_writes=[];job_checks=[];all_dmagaps=[];all_publishgaps=[];dma_read_count=0;active_gate_writes=0
for j,events in sorted(jobs.items()):
 active=[r for r in events if r[8]];stw=[r for r in active if r[4] and off(r[2]) in scatter];reads=[r for r in events if r[5]==1 and not r[4] and off(r[2]) in scatter];all_dma=[r for r in events if r[5]==1]
 fw=[r for r in active if r[5] or r[6]];foreign.extend(fw)
 gw=[r for r in events if r[4] and off(r[2])==0x1205];gate_writes.extend(gw);active_gate_writes+=sum(r[8] for r in gw)
 final_write={off(r[2]):r[3] for r in stw}
 model_words=[j*k for n,k in zip(counts,steps) for _ in range(n)]
 model_bytes={0x10308+4*i+k:(v>>(8*k))&255 for i,v in enumerate(model_words) for k in range(2)}
 poswrites={off(r[2]):r[3] for r in active if r[4] and off(r[2]) in positions}
 model_pos={0x12b50+2*i+k:((j*v)>>(8*k))&255 for i,v in enumerate(steps) for k in range(2)}
 first_consumer=min((r[9] for r in all_dma),default=None);lastwrite=max(r[9] for r in stw)
 pub=[r for r in gw if r[1]==0x038862 and r[3]&0x82==0x82]
 ck={'exact_160_scatter_writes':len(stw)==160 and final_write==model_bytes,'five_position_model':poswrites==model_pos,'no_active_foreign_access':not fw,'no_active_gate_write':not any(r[8] for r in gw),'HDMA_reads_only_after_output_complete':all(r[9]>lastwrite for r in all_dma),'HDMA_reads_match_new_output':all(r[3]==final_write[off(r[2])] for r in reads),'all_160_output_bytes_consumed':{off(r[2]) for r in reads}==scatter,'original_HDMa1_and7_mask_setup_seen':bool(pub)}
 assert all(ck.values()),(j,ck)
 gaps={'last_scatter_write_to_first_HDMA_read':first_consumer-lastwrite,'last_scatter_write_to_first_038862_queue_write':pub[0][9]-lastwrite}
 all_dmagaps.append(gaps['last_scatter_write_to_first_HDMA_read']);all_publishgaps.append(gaps['last_scatter_write_to_first_038862_queue_write']);dma_read_count+=len(all_dma)
 job_checks.append({'job':j,'entry_frame':active[0][0],'last_output_write_frame':stw[-1][0],'first_HDMA_read_frame':all_dma[0][0],'first_HDMA_read_active':bool(all_dma[0][8]),'HDMA_watched_range_read_count':len(all_dma),'checks':ck,'clock_gaps_from_last_scatter_write':gaps})
result={'scope':'Independent read-only actual-ROM and existing 600-frame trace audit. No new emulator run or changes to ROM/repository/save. Natural source only; no inserted delay or live SA-1 publication proof.','source_rom_sha256':h(rom),'samples':samples,'boundaries':{'rows':len(bounds),'job_ids_contiguous_1_to_236':[r[0] for r in bounds]==list(range(1,237)),'all_exact_native_ABI_and_return':all(abi_checks),'all_root_exits_A_equals_job_index':all(r[10]==r[0] for r in bounds),'frame_range':[bounds[0][1],bounds[-1][1]],'observer_jobs_agree':summary['publication_jobs']==len(bounds),'final_job_active':summary['final_job_active'],'observer_summary':summary},'publication':{'watched_event_rows':len(rows),'origin_counts':dict(collections.Counter(r[5] for r in rows)),'active_job_foreign_events':len(foreign),'active_job_gate_writes':active_gate_writes,'completed_jobs_checked':len(job_checks),'all_checks_pass':all(all(j['checks'].values()) for j in job_checks),'HDMA_watched_range_reads_after_first_entry':dma_read_count,'last_scatter_write_to_first_HDMA_read_clocks':{'min':min(all_dmagaps),'max':max(all_dmagaps),'median':statistics.median(all_dmagaps)},'last_scatter_write_to_first_038862_queue_write_clocks':{'min':min(all_publishgaps),'max':max(all_publishgaps)},'note':'Gate is one byte at $1205; it is the pending HDMA mask, not hardware $420C. Gaps start at final observed scatter store, not root return. Origin1 PC values identify the interrupted CPU location and do not make those hardware reads software instructions.'},'jobs_sha256':h(json.dumps(job_checks,sort_keys=True).encode()),'input_artifact_sha256':{suffix:h(path(suffix).read_bytes()) for suffix in ['.publication.tsv','.publication-boundaries.tsv','.observer-summary.json']}}
b=result['boundaries'];result['passed']=all(b[k] for k in ['job_ids_contiguous_1_to_236','all_exact_native_ABI_and_return','all_root_exits_A_equals_job_index','observer_jobs_agree']) and not b['final_job_active'] and len(job_checks)==len(bounds)==236 and not foreign and not active_gate_writes and result['publication']['all_checks_pass']
Path(args.out).write_text(json.dumps(result,indent=2)+'\n')
assert result['passed'],'boundary/publication aggregate did not pass'
print(json.dumps({k:v for k,v in result.items() if k not in ('jobs','samples')},indent=2));print('sample checks',[(s['case'],all(s['checks'].values()),s['unique_written_bytes'],s['rom_table_reads']) for s in samples])
