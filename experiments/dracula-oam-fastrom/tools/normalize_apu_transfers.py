"""Compare APU command values and ordered port-2/3 transfer pairs.
Only consecutive identical transfer pairs are collapsed. Command repetitions are
retained; timestamps are intentionally excluded and must be reported separately.
No audio payload bytes are written to the publicable result.
"""
from pathlib import Path
import json,sys,hashlib
r=Path(__file__).resolve().parents[1]
name=sys.argv[1];out={};reference=None;reference_pairs=None;reference_commands=None
for kind in ['original','control','fast']:
 p=r/f'private/{name}-{kind}.ppu.tsv';tokens=[];pending=None;unpaired=[];writes=0;pair_count=0;commands=[]
 for line in p.read_text().splitlines():
  v=list(map(int,line.split()));frame,clock,vc,hc,addr,value=v;addr&=65535;writes+=1
  if addr==0x2142:
   if pending is not None:unpaired.append(['superseded_2142',pending])
   pending=value
  elif addr==0x2143:
   if pending is None:unpaired.append(['orphan_2143',value]);continue
   token=['pair',pending,value];pending=None;pair_count+=1
   if not tokens or tokens[-1]!=token:tokens.append(token)
  else:
   token=['command',addr,value];tokens.append(token);commands.append([frame,clock,addr,value])
 if pending is not None:unpaired.append(['trailing_2142',pending])
 pairs=[]
 for token in tokens:
  if token[0]=='pair' and (not pairs or pairs[-1]!=token):pairs.append(token)
 command_values=[x[2:] for x in commands]
 if reference is None:reference=tokens;reference_pairs=pairs;reference_commands=command_values
 out[kind]={'writes':writes,'raw_pairs':pair_count,'normalized_pair_count':sum(x[0]=='pair' for x in tokens),'normalized_stream_equal':tokens==reference,'separately_normalized_pair_count':len(pairs),'transfer_payload_sequence_equal':pairs==reference_pairs,'command_value_sequence_equal':command_values==reference_commands,'normalized_stream_sha256':hashlib.sha256(json.dumps(tokens,separators=(',',':')).encode()).hexdigest(),'unpaired_count':len(unpaired),'commands_with_frame_and_clock':commands}
(r/f'results/{name}-apu-normalized.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:{a:b for a,b in v.items() if a!='commands_with_frame_and_clock'} for k,v in out.items()}))
