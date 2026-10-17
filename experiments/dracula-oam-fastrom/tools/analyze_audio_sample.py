import json,csv,sys
from pathlib import Path
import numpy as np
from scipy.signal import correlate,correlation_lags
root=Path(__file__).resolve().parents[1];name=sys.argv[1]
def audio(k):return np.fromfile(root/f'private/{name}-{k}.f64',dtype='<f8').reshape(-1,2)
ref=audio('original');out={'format':'48000Hz stereo float64, interleaved','lag_convention':'positive lag means target is delayed relative to reference','builds':{}}
def stats(a,b):
 n=min(len(a),len(b));a=a[:n];b=b[:n]
 def met(x,y):
  d=x-y;en=float(np.sum(x*x));ey=float(np.sum(y*y));return {'rms_reference':float(np.sqrt(np.mean(x*x))),'rms_target':float(np.sqrt(np.mean(y*y))),'energy_ratio':ey/en if en else None,'correlation':float(np.sum(x*y)/np.sqrt(en*ey)) if en and ey else None,'rmse':float(np.sqrt(np.mean(d*d))),'max_abs_error':float(np.max(np.abs(d))),'identical_fraction':float(np.mean(x==y))}
 cc=sum(correlate(b[:,ch],a[:,ch],mode='full',method='fft') for ch in range(2));lags=correlation_lags(n,n);valid=np.abs(lags)<=4800;lag=int(lags[valid][np.argmax(cc[valid])])
 if lag>0:x=a[:-lag];y=b[lag:]
 elif lag<0:x=a[-lag:];y=b[:lag]
 else:x=a;y=b
 return {'samples_per_channel':n,'unaligned':met(a,b),'best_lag_samples':lag,'aligned':met(x,y)}
for k in ['original','control','fast']:
 b=audio(k);entry={'samples_per_channel':len(b),'all':stats(ref,b),'one_second_windows':[],'nonfinite':int(np.sum(~np.isfinite(b))),'peak':float(np.max(np.abs(b)))}
 for start in range(0,min(len(ref),len(b)),48000):
  end=min(start+48000,len(ref),len(b));entry['one_second_windows'].append({'start_sample':start,**stats(ref[start:end],b[start:end])})
 # Long exact-zero runs can indicate a reset/quiet phase; do not call them defects without comparison.
 zero=np.all(b==0,axis=1);edges=np.diff(np.r_[False,zero,False].astype(int));starts=np.where(edges==1)[0];ends=np.where(edges==-1)[0];entry['zero_runs_at_least_10ms']=[{'start':int(s),'length':int(e-s)} for s,e in zip(starts,ends) if e-s>=480]
 out['builds'][k]=entry
(root/f'results/{name}-pcm-statistics.json').write_text(json.dumps(out,indent=2)+'\n')
for k,e in out['builds'].items():
 print(k,'global',e['all'],'zero',e['zero_runs_at_least_10ms'])
 print('windows',[(round(w['start_sample']/48000,3),w['best_lag_samples'],w['aligned']['correlation'],w['aligned']['energy_ratio'],w['aligned']['rmse']) for w in e['one_second_windows']])
