import os,sys,subprocess,wave,array,json
from pathlib import Path
r=Path(__file__).resolve().parents[1]
for k,m in [("original","0"),("control","0"),("fast","1")]:
 stem="final-audio-"+k
 raw=r/"private"/(stem+".f64")
 env={**os.environ,"SFC_TEST_MEMSEL":m,"SFC_AUDIO_RAW":str(raw),"SFC_OBSERVER_OFF":"1"}
 cmd=[sys.executable,str(r.parent/"goemon-rev2/recovery/run_bounded.py"),"--record",str(r/"results"/(stem+"-run.json")),"--",str(r/"private-next/dracula-probe"),str(r/"private"/(k+".sfc")),str(r/"tools/manifest.bml"),str(r/"private/ipl.rom"),"600",str(r/"private"/stem),str(r/"tools/final-geared-fight2.inputs.txt"),str(r/"private/final-geared-ready.state")]
 subprocess.run(cmd,env=env,check=True)
 samples=array.array("d");samples.frombytes(raw.read_bytes());pcm=array.array("h",[round(max(-1,min(1,x))*32767) for x in samples])
 with wave.open(str(r/"private"/(stem+".wav")),"wb") as w:w.setnchannels(2);w.setsampwidth(2);w.setframerate(48000);w.writeframes(pcm.tobytes())
