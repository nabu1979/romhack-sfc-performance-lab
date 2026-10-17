import os
import json,sys
from pathlib import Path
r=Path(__file__).resolve().parent/'experiments/goemon-rev2/recovery/private/runs'
def normalized(name):
 rows=[]
 for l in (r/(name+'.ppu.tsv')).read_text().splitlines():
  f,c,v,h,a,value=map(int,l.split());rows.append((a&65535,value))
 out=[];i=0
 while i<len(rows):
  a,v=rows[i]
  if a==0x2142 and i+1<len(rows) and rows[i+1][0]==0x2143:
   item=(a,v,rows[i+1][1]);i+=2
  else:item=(a,v);i+=1
  if not out or out[-1]!=item:out.append(item)
 return rows,out
x,nx=normalized(sys.argv[1]);y,ny=normalized(sys.argv[2]);print(json.dumps({'a':sys.argv[1],'b':sys.argv[2],'raw_writes':[len(x),len(y)],'raw_equal':x==y,'normalized_operations':[len(nx),len(ny)],'normalized_equal':nx==ny,'normalization':'Adjacent $2142/$2143 pairs; collapse consecutive identical operations. Does not prove accepted-write timing or perceptual equality.'},indent=2))
