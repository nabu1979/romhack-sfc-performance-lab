import numpy as np,json,sys
from scipy.signal import stft
from pathlib import Path
r=Path(__file__).resolve().parents[1];name=sys.argv[1];ref=np.fromfile(r/f'private/{name}-original.f64',dtype='<f8').reshape(-1,2)
def compare(a,b):
 n=min(len(a),len(b));a=a[:n];b=b[:n]
 _,_,za=stft(a[:,0],fs=48000,nperseg=2048,noverlap=1536,boundary=None);_,_,zb=stft(b[:,0],fs=48000,nperseg=2048,noverlap=1536,boundary=None)
 ma=np.abs(za);mb=np.abs(zb);ea=np.linalg.norm(ma,axis=0);eb=np.linalg.norm(mb,axis=0);active=(ea>1e-4)&(eb>1e-4);cos=np.sum(ma*mb,axis=0)/(ea*eb+1e-300)
 nblock=n//480;env_a=np.sqrt(np.mean(a[:nblock*480].reshape(nblock,480,2)**2,axis=(1,2)));env_b=np.sqrt(np.mean(b[:nblock*480].reshape(nblock,480,2)**2,axis=(1,2)))
 return {'active_stft_windows':int(sum(active)),'total_stft_windows':len(active),'active_stft_cosine_mean':float(np.mean(cos[active])) if any(active) else None,'active_stft_cosine_p05':float(np.percentile(cos[active],5)) if any(active) else None,'rms_envelope_10ms_correlation':float(np.corrcoef(env_a,env_b)[0,1]),'rms_envelope_10ms_relative_rmse':float(np.sqrt(np.mean((env_a-env_b)**2))/np.sqrt(np.mean(env_a**2))),'energy_ratio':float(np.sum(b*b)/np.sum(a*a))}
out={}
for k in ['control','fast']:
 b=np.fromfile(r/f'private/{name}-{k}.f64',dtype='<f8').reshape(-1,2);entry={}
 for sec in range(min(len(ref),len(b))//48000):
  start=sec*48000;end=start+48000
  entry[str(sec)]={'unaligned':compare(ref[start:end],b[start:end]),'music_offset_1534_samples':compare(ref[start+1534:end+1534],b[start:end])}
 out[k]=entry
(r/f'results/{name}-spectral-statistics.json').write_text(json.dumps(out,indent=2)+'\n')
for k,v in out.items():print(k,[(sec,round(x['unaligned']['active_stft_cosine_mean'],4),round(x['music_offset_1534_samples']['active_stft_cosine_mean'],4)) for sec,x in v.items()])
