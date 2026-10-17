from pathlib import Path
import subprocess,json
from fractions import Fraction
from PIL import Image
root=Path('/tmp/goemon-video-review');out=Path('/workspace/scratch/879b949cdddc/goemon-video-review');out.mkdir(exist_ok=True)
fps=Fraction(315000000,88)*6/(262*1364-2);rows=[]
for scene in ['night','pause']:
 paths=[root/'private'/f'{scene}-{rom}'/f'{scene}-{rom}.frame-%d.ppm' for rom in ['source','fast']]
 im=Image.open(str(paths[0]).replace('%d','0'));w,h=im.size
 target=out/f'{scene}-original-v02-normal-speed.mp4';filter=f"[0:v]pad=iw:ih+36:0:36:black,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='Original':x=12:y=8:fontsize=20:fontcolor=white[a];[1:v]pad=iw:ih+36:0:36:black,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='v0.2':x=12:y=8:fontsize=20:fontcolor=white[b];[a][b]hstack=inputs=2,setsar=1[v]"
 cmd=['ffmpeg','-hide_banner','-loglevel','error','-n']
 for p in paths:cmd+=['-framerate',str(fps),'-start_number','0','-i',str(p)]
 cmd+=['-filter_complex',filter,'-map','[v]','-frames:v','300','-an','-c:v','libx264','-preset','slow','-crf','10','-profile:v','high','-pix_fmt','yuv420p','-movflags','+faststart','-threads','2',str(target)]
 subprocess.run(cmd,check=True)
 probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(target)]));rows.append(dict(scene=scene,frames=300,fps=str(fps),fps_decimal=float(fps),source_dimensions=[w,h],argv=cmd,output=str(target),ffprobe=probe));print(scene,target.stat().st_size,flush=True)
(root/'evidence/encoding.json').write_text(json.dumps(rows,indent=2)+'\n')
