from pathlib import Path
import csv,json
R=Path(__file__).resolve().parent;P=R/'private/runs';out={}
for prefix in ['original','candidate4']:
 events=[]
 for f in range(600,14401,600):
  p=P/f'{prefix}_attract{f}.updates.csv'
  for row in csv.DictReader(p.open()):events.append({'frame':f-600+int(row['frame']),'oam':row['oam'],'obj':row.get('objects_bank_normalized',row['objects']),'mode':row['mode']})
 groups=[]
 for e in events:
  if not groups or e['frame']-groups[-1][-1]['frame']>60:groups.append([])
  groups[-1].append(e)
 out[prefix]=[{'first':g[0]['frame'],'last':g[-1]['frame'],'updates':len(g),'span_frames':g[-1]['frame']-g[0]['frame']+1,'non_update_frames':g[-1]['frame']-g[0]['frame']+1-len(g),'largest_gap':max(b['frame']-a['frame']for a,b in zip(g,g[1:]))}for g in groups]
 print(prefix,out[prefix])
 # Private events retain exact game-generated hashes only, no dump.
 (R/'private'/f'{prefix}-demo-events.json').write_text(json.dumps(groups))
(R/'report/attract-timing-summary.json').write_text(json.dumps(out,indent=2)+'\n')
