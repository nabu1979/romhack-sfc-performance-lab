import os,sys,json,subprocess,hashlib,wave,array,platform
from pathlib import Path
R=Path('/workspace/scratch/879b949cdddc/goemon-release-validation/experiments/goemon-rev2/recovery');O=Path('/tmp/goemon-audio-comparison');sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();entries=[]
for window,state,inp in [('lake-pause','stage7enterlake','pauseonce'),('stage9-escape','stage9-walltarget','breakwall')]:
 for rom,memsel in [('source','0'),('fast','1')]:
  name=window+'-'+rom;stem=O/'private'/name;raw=Path(str(stem)+'.f64le');cmd=[str(R/'private/goemon-probe'),str(R/'private'/f'{rom}.sfc'),str(R/'source/manifest.bml'),str(R/'private/ipl.rom'),'300',str(stem),str(R/'private'/f'{inp}.txt'),str(R/'private/runs'/f'{state}.state')];env={k:v for k,v in os.environ.items() if not k.startswith('SFC_')};env.update(SFC_TEST_MEMSEL=memsel,SFC_AUDIO_RAW=str(raw));manifest={'argv':cmd,'environment':{k:v for k,v in env.items() if k.startswith('SFC_')},'input_sha256':{p:sha(p) for p in [cmd[0],cmd[1],cmd[2],cmd[3],cmd[6],cmd[7]]},'window':window,'variant':rom,'frames_requested':300}
  (O/'evidence'/f'{name}.inputs.json').write_text(json.dumps(manifest,indent=2)+'\n')
  subprocess.run([sys.executable,str(R/'run_bounded.py'),'--record',str(O/'evidence'/f'{name}.run.json'),'--',*cmd],env=env,check=True)
  values=array.array('d');values.frombytes(raw.read_bytes());assert sys.byteorder=='little' and values.itemsize==8 and len(values)%2==0
  pcm=array.array('h',(round(max(-1,min(1,v))*32767) for v in values));wav=Path(str(stem)+'.wav')
  with wave.open(str(wav),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(pcm.tobytes())
  entries.append({'window':window,'variant':rom,'wav_path':str(wav),'wav_sha256':sha(wav),'raw_sha256':sha(raw),'raw_bytes':raw.stat().st_size,'sample_frames':len(values)//2,'duration_seconds':len(values)/2/48000,'channels':2,'sample_rate_hz':48000,'wav_format':'signed little-endian PCM16','raw_format':'interleaved float64 little-endian','normalization':'none; clamp [-1,1], round x32767 identically for both','peak_abs':max(map(abs,values)),'listened':False})
  (O/'evidence'/'audio-manifest.json').write_text(json.dumps({'platform':platform.platform(),'python':sys.version,'byteorder':sys.byteorder,'runs':entries,'listening_status':'Not listened; no perceptual pass claimed.','scope':'private local comparison only; do not publish copyrighted game audio'},indent=2)+'\n')
print('ALL_FOUR_DONE',flush=True)
