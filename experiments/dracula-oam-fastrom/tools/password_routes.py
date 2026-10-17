from pathlib import Path
import json,subprocess,sys
root=Path(__file__).resolve().parents[1]
passwords={'4-1':['2000','1203','0201','0100'],'6-1':['2002','1203','0201','2100'],'7-1':['2000','1303','0302','0200'],'8-1':['2002','1203','0202','2200'],'9-1':['2003','1203','0202','3200'],'A-1':['2001','1303','0303','1300'],'B-1':['2003','1003','0003','3300'],'B-3':['2003','1303','0303','3300'],'B-4':['3000','1203','0200','0010']}
for tag in ['B-4','B-3','4-1','6-1','8-1','A-1','9-1','7-1','B-1']:
 rows=passwords[tag]
 x=y=palette=0;keys=[]
 for ty,row in enumerate(rows):
  for tx,v in enumerate(map(int,row)):
   if not v:continue
   keys += [256 if tx>x else 512]*abs(tx-x)+[1024 if ty>y else 2048]*abs(ty-y);x,y=tx,ty
   keys += [16]*((v-palette)%4);palette=v;keys +=[128]
 keys += [4096]
 p=root/f'tools/password-{tag}.txt';p.write_text(''.join(f'{10+i*8+j} {k}\n' for i,k in enumerate(keys) for j in range(2)))
 if len(sys.argv)>1 and sys.argv[1]=='--run':subprocess.run([sys.executable,str(root/'tools/run_sample.py'),'original','simon-entry-'+tag,str(max(900,len(keys)*8+500)),str(p),str(root/'private/password-simon-empty.state')],check=True)
(root/'results/password-candidates.json').write_text(json.dumps({'name':'SIMON','symbol_order':['blank','axe','holy_water','heart'],'passwords':passwords,'source':'https://revelation12.sakura.ne.jp/history/data/09_01.htm'},indent=2))
