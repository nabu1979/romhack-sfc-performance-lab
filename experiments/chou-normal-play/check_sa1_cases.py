from pathlib import Path
import json,statistics
R=Path(__file__).resolve().parent;P=R/'private/runs';cases=[]
for i in range(30):
 stem=f'sa1-combined-case{i}v5';a=(P/f'cull-oam-capture30.case{i}.output').read_bytes();b=bytearray((P/f'{stem}.sa1.bwram.output').read_bytes());before=(P/f'cull-oam-capture30.case{i}.input').read_bytes();written=set()
 for line in (P/f'cull-oam-capture30.case{i}.bus.tsv').read_text().splitlines():
  _,addr,_,w=map(int,line.split());bank=addr>>16;lo=addr&65535
  if w and(bank==0x7e or bank<0x40 and lo<0x2000):written.add(lo)
 for p in range(0x11b1,0x13d1,2):
  if p in written and p+1 in written:
   v=int.from_bytes(b[p:p+2],'little');assert 0x647d<=v<=0x7170,(i,hex(p),hex(v));b[p:p+2]=(v-0x6000).to_bytes(2,'little')
 # Original capture includes its CPU stack; SA-1 uses its private I-RAM stack.
 dif=[p for p,(x,y)in enumerate(zip(a,b))if x!=y and not 0x100<=p<0x200]
 o=json.loads((P/f'cull-oam-capture30.case{i}.json').read_text());s=json.loads((P/f'{stem}.sa1.json').read_text());regok=all(o['exit'][k]==s['exit'][k]for k in [0,1,2,5,6,7]) and s['exit'][4]==0x6000
 assert not dif and regok,(i,dif[:20],o['exit'],s['exit'])
 cases.append({'case':i,'original_master_clocks':o['cycles'],'sa1_master_clocks':s['cycles'],'oam_544_equal':a[0xf100:0xf320]==b[0xf100:0xf320],'normalized_nonstack_wram_equal':not dif,'result_registers_equal':regok})
r={'scope':'isolated combined culling+OAM; full128KiB input host-seeded before execution; no live transfer cost included','cases':cases,'mean_original_master_clocks':statistics.mean(x['original_master_clocks']for x in cases),'mean_sa1_master_clocks':statistics.mean(x['sa1_master_clocks']for x in cases)}
(R/'report/sa1-isolated-summary.json').write_text(json.dumps(r,indent=2)+'\n');print({k:v for k,v in r.items()if k!='cases'})
