import os,sys,json,csv,subprocess,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1];name,state,frames,inp=sys.argv[1:5];frames=int(frames)
for kind,m in [('original','0'),('control','0'),('fast','1')]:
 stem=name+'-'+kind
 cmd=[sys.executable,str(root.parent/'goemon-rev2/recovery/run_bounded.py'),'--record',str(root/f'results/{stem}-run.json'),'--',str(root/'private-next/dracula-probe'),str(root/f'private/{kind}.sfc'),str(root/'tools/manifest.bml'),str(root/'private/ipl.rom'),str(frames),str(root/f'private/{stem}'),str(root/inp),str(root/f'private/{state}.state')]
 subprocess.run(cmd,check=True,env={**os.environ,'SFC_TEST_MEMSEL':m,'SFC_PPU_TRACE':'1','SFC_APU_ONLY':'1'})
def av(k):return list(csv.DictReader((root/f'private/{name}-{k}.av.csv').open()))
def jobs(k):return [list(map(int,l.split())) for l in (root/f'private/{name}-{k}.oam.tsv').read_text().splitlines()]
def apu(k):return [l.split()[4:] for l in (root/f'private/{name}-{k}.ppu.tsv').read_text().splitlines()]
a=av('original');ja=jobs('original');out={'state':state,'state_sha256':hashlib.sha256((root/f'private/{state}.state').read_bytes()).hexdigest(),'input':inp,'input_sha256':hashlib.sha256((root/inp).read_bytes()).hexdigest(),'frames':frames,'instruction_observer_enabled':not bool(os.environ.get('SFC_OBSERVER_OFF')),'builds':{}}
for k in ['original','control','fast']:
 b=av(k);j=jobs(k);out['builds'][k]={'video_rows':len(b),'reference_video_rows':len(a),'oam_call_count_equal':len(j)==len(ja),'normal':int(b[-1]['normal_nmi']),'busy':int(b[-1]['busy_nmi']),'oam_calls':len(j),'oam_clocks':sum(x[2] for x in j),'video_diff_frames':sum(x['video']!=y['video'] for x,y in zip(a,b)),'oam_output_diffs':sum(x[3]!=y[3] for x,y in zip(ja,j)),'apu_commands_equal':apu(k)==apu('original'),'apu_writes':len(apu(k)),'high_rom_oam':int(b[-1]['high_rom_oam']),'high_rom_other':int(b[-1]['high_rom_other'])}
(root/f'results/{name}-comparison.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
