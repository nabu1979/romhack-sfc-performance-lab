import csv,json,sys
from pathlib import Path
csv.field_size_limit(100000000)
p=Path(sys.argv[1]);bad=[];rows=0;startup=0
metadata=Path(str(p).replace(".audit.tsv",".inputs.json"))
if metadata!=p and metadata.exists():
 info=json.loads(metadata.read_text())
 if info.get("fast_guarded") or info.get("observer_off"):
  print(json.dumps({"audit":p.name,"passed":False,"reason":"Effective-address audit disabled for this run; fast-guarded and observer-off runs cannot pass this checker"}));sys.exit(1)
allow_startup="--allow-original-startup" in sys.argv
for x in csv.DictReader(p.open(),delimiter='\t'):
 rows+=1
 sa1=x['region']=='4'
 if allow_startup and x['region']=='0' and int(x['d'],16)<0x6000:
  startup+=1;continue
 if int(x['pc'],16)>=0x100000 and not sa1:continue
 if x['mode']=='move':
  operand=int(x['arg'],16)
  if any(bank in [0x7e,0x7f] for bank in [operand&255,operand>>8]):
   bad.append({'pc':x['pc'],'mode':'move','d':x['d'],'dbr':x['dbr'],'bank_operand':hex(operand),'reason':'Resident block move still references original WRAM bank'})
 for a in (int(a,16) for a in x['effective'].split(',') if a):
  if (sa1 and not a&0x400000 and (a&65535)<0x6000 and not 0x2200<=(a&65535)<0x2400 and x['mode'] not in ['stack','stackIndirect','immediate','immediateA','immediateX','absolutePC','relative','relativeWord','implied','move']) or 0x7e0000<=a<0x800000 or (not a&0x400000 and a&65535<0x2000 and x['mode'] not in ['stack','stackIndirect','immediate','immediateA','immediateX','absolutePC','relative','relativeWord','implied','move']):
   bad.append({'pc':x['pc'],'mode':x['mode'],'d':x['d'],'dbr':x['dbr'],'effective':hex(a)});break
out={'audit':p.name,'contexts':rows,'original_startup_contexts_exempted':startup,'unexpected_wram_accesses':bad,'scope':'Resident SCPU and cloned SA1 observed memory accesses; optional original startup region with D<6000 is exempt; stack and non-WRAM block moves require separate typed review; SA1 system MMIO allowed only2200..23ff'}
print(json.dumps(out,indent=2));sys.exit(bool(bad) or rows==0)


