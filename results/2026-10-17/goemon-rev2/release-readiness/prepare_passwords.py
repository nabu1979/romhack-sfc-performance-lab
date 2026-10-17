import os
import json
from pathlib import Path
r=Path(os.environ.get("GOEMON_RECOVERY_ROOT", "experiments/goemon-rev2/recovery")).resolve()
rows=['あいうえおやゆよわ','かきくけこらりるれろ','さしすせそがぎぐげご','たちつてとざじずぜぞ','なにぬねのだぢづでど','はひふへほぱぴぷぺぽ','まみむめも']
pos={c:(x,y) for y,row in enumerate(rows) for x,c in enumerate(row)}
passwords={3:'でれすづづへぱまけじづうこづぴそむのくくりゆむぴむでぴのあざず',4:'そかぷこはじいしゆとがつひこせぽとるだぎはにざせつさせるはなが',5:'たおぬそさごゆもぎほがちうぐそよてれぞがひぬじわそしそれひれそ',6:'かそづななでへぜぢぬだまへぜちやすぜろほおけぴりおにちおなげし',7:'やむうじぐなむにはぴぺぜわてれいだそつけぺじぬうれげれそぐとむ',8:'ろづひれだぞもざつぜぐじぐさだつぺきせいだどそどじらもそだてこ',9:'だほめつめおぎさりふえここらこぜふめひぺつほるほはうかめつがよ'}
meta={}
for stage,s in passwords.items():
 assert len(s)==31;x=y=f=0;inp=[]
 def press(m):
  global f
  inp.extend([f'{f} {m}',f'{f+1} {m}']);f+=8
 for ch in s:
  nx,ny=pos[ch]
  # Return to first column, then move vertically; no passage through footer controls.
  for _ in range(x):press(512)
  for _ in range(abs(ny-y)):press(1024 if ny>y else 2048)
  for _ in range(nx):press(256)
  press(32768);x,y=nx,ny
 name=f'password{stage}'
 (r/'private'/f'{name}.txt').write_text('\n'.join(inp)+'\n');meta[str(stage)]={'input':name,'frames':f+600,'password_source':'https://120en.net/yukihimememo.html'}
(r/'password-routes.json').write_text(json.dumps(meta,indent=2))
print(meta)
