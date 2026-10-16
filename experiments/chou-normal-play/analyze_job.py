from pathlib import Path
import json,collections
R=Path(__file__).resolve().parent;P=R/'private/runs';ins=set();outs=set();freq=collections.Counter();bad=[]
def off(a):
 b=a>>16;l=a&65535
 if b in [0x7e,0x7f]:return a-0x7e0000
 if b&0x7f<0x40 and l<0x2000:return l
 return None
def ranges(s):
 out=[]
 for v in sorted(s):
  if out and v==out[-1][1]:out[-1][1]+=1
  else:out.append([v,v+1])
 return out
cases=[]
for i in range(30):
 seen=set();inp=set();out=set()
 for l in (P/f'cull-oam-capture30.case{i}.bus.tsv').read_text().splitlines():
  pc,a,v,w=map(int,l.split());a=off(a)
  if a is None:continue
  if w:seen.add(a);out.add(a)
  elif a not in seen:inp.add(a)
 ins|=inp;outs|=out
 cases.append({'case':i,'inputs':len(inp),'outputs':len(out),'cycles':json.loads((P/f'cull-oam-capture30.case{i}.json').read_text())['cycles']})
r={'scope':'finite 30 naturally captured combined jobs, not all-state closure','cases':cases,'input_union_bytes':len(ins),'output_union_bytes':len(outs),'input_ranges':ranges(ins),'output_ranges':ranges(outs)}
(R/'private/job-data-observed.json').write_text(json.dumps(r,indent=2)+'\n')
print('input',len(ins),[(hex(a),hex(b),b-a)for a,b in ranges(ins)]);print('output',len(outs),[(hex(a),hex(b),b-a)for a,b in ranges(outs)])
