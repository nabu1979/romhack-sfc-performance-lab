"""Bounded observer-off three-build PCM capture from an ordinary input state."""
import os,sys,subprocess,wave,array,json,hashlib
from pathlib import Path
r=Path(__file__).resolve().parents[1]
name,state,frames,inputs=sys.argv[1:];out={}
for k,m in [('original','0'),('control','0'),('fast','1')]:
 stem=name+'-'+k;raw=r/'private'/(stem+'.f64');record=r/'results'/(stem+'-run.json')
 if raw.exists() or record.exists():raise SystemExit('Refusing overwrite '+stem)
 env={**os.environ,'SFC_TEST_MEMSEL':m,'SFC_AUDIO_RAW':str(raw),'SFC_OBSERVER_OFF':'1'}
 cmd=[sys.executable,str(r.parent/'goemon-rev2/recovery/run_bounded.py'),'--record',str(record),'--',str(r/'private-next/dracula-probe'),str(r/'private'/(k+'.sfc')),str(r/'tools/manifest.bml'),str(r/'private/ipl.rom'),frames,str(r/'private'/stem),str(r/inputs),str(r/'private'/(state+'.state'))]
 subprocess.run(cmd,env=env,check=True)
 data=raw.read_bytes();samples=array.array('d');samples.frombytes(data);pcm=array.array('h',[round(max(-1,min(1,x))*32767) for x in samples])
 with wave.open(str(r/'private'/(stem+'.wav')),'wb') as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(pcm.tobytes())
 out[k]={'sha256_f64':hashlib.sha256(data).hexdigest(),'stereo_samples':len(samples)//2,'sample_rate_hz':48000,'peak':max(map(abs,samples)),'rms':(sum(x*x for x in samples)/len(samples))**.5}
for k in out:out[k]['byte_equal_original']=out[k]['sha256_f64']==out['original']['sha256_f64']
(r/'results'/(name+'-statistics.json')).write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
