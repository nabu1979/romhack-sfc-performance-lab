import argparse,csv,hashlib,json,sys
from pathlib import Path
csv.field_size_limit(100000000)
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--audits',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
R=Path(__file__).resolve().parents[1];source=args.source.read_bytes()
assert len(source)==0x80000 and hashlib.sha256(source).hexdigest()=='47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043'
args.output.mkdir(parents=True,exist_ok=True)
def off(pc):return (pc>>16)*0x8000+(pc&0x7fff)
inv={k:set() for k in ['low_absolute','long_wram','indirect_jump','long_control']};lowlong=set()
for f in args.audits.glob('*.audit.tsv'):
 if '-v' in f.name or f.name.startswith('v'):continue
 for r in csv.DictReader(f.open(),delimiter='\t'):
  pc=int(r['pc'],16);op=int(r['op'],16);a=int(r['arg'],16);b=int(r['dbr'],16);mode=r['mode']
  if pc>=0x100000 or not pc&0x8000:continue
  if mode in ['absolute','absoluteX','absoluteY'] and a<0x2000 and b<0x40 and op not in [0x20,0x4c]:
   effective=[int(a,16) for a in r['effective'].split(',') if a]
   if effective and all((a&0xffff)<0x2000 for a in effective):inv['low_absolute'].add(pc)
  if mode in ['absoluteLong','absoluteLongX'] and op not in [0x22,0x5c]:
   if 0x7d0000<=a<0x800000:inv['long_wram'].add(pc)
   elif a<0x2000:lowlong.add(pc)
  if op==0x6c and a<0x2000:inv['indirect_jump'].add(pc)
  if op in [0x22,0x5c] and int(r['region'],16)==2 and a<0x100000:inv['long_control'].add(pc)
# Candidate observations may reveal source control-flow not reached at the old
# speed. Derive patches only from verified original instruction boundaries.
for f in args.audits.glob('*.audit.tsv'):
 if '-v' not in f.name and not f.name.startswith('v'):continue
 for r in csv.DictReader(f.open(),delimiter='\t'):
  pc=int(r['pc'],16);observed_op=int(r['op'],16)
  if r['region']=='4' and 0x208000<=pc<0x300000 and pc&0x8000:pc-=0x200000
  elif pc>=0x100000 or not pc&0x8000:continue
  p=off(pc)
  if p>=len(source) or source[p]!=observed_op:continue
  op=observed_op;mode=r['mode'];b=int(r['dbr'],16)
  a=int.from_bytes(source[p+1:p+3],'little')
  if mode in ['absolute','absoluteX','absoluteY'] and a<0x2000 and b<0x40 and op not in [0x20,0x4c]:
   effective=[int(x,16) for x in r['effective'].split(',') if x]
   if effective and all((x&0xffff)<0x2000 for x in effective):inv['low_absolute'].add(pc)
  if op in [0x22,0x5c] and r['region']=='4':
   target=int.from_bytes(source[p+1:p+4],'little')
   if target<0x100000:inv['long_control'].add(pc)
  if op==0x6c and a<0x2000:inv['indirect_jump'].add(pc)
  if mode in ['absoluteLong','absoluteLongX'] and op not in [0x22,0x5c]:
   a=int.from_bytes(source[p+1:p+4],'little')
   if 0x7d0000<=a<0x800000:inv['long_wram'].add(pc)
   elif a<0x2000:lowlong.add(pc)
for name in ['coldboot-static-reviewed-sites.json','normal-static-reviewed-sites.json','demo-freeze-reviewed-sites.json','demo-rotation-reviewed-sites.json']:
 reviewed=json.loads((R/'source'/name).read_text())
 for k in inv:inv[k].update(reviewed.get(k,[]))
(args.output/'coldboot-expanded-sites.json').write_text(json.dumps({k:sorted(v) for k,v in inv.items()},indent=2)+'\n')
(args.output/'coldboot-low-long-sites.json').write_text(json.dumps(sorted(lowlong))+'\n')
print({k:len(v) for k,v in inv.items()},'lowlong',len(lowlong))

