import numpy as np,json
from scipy.signal import correlate,correlation_lags,stft
from pathlib import Path
r=Path(__file__).resolve().parents[1];ref=np.fromfile(r/'private/late-life-audio-original.f64',dtype='<f8').reshape(-1,2);out={}
def stats(a,b):
 n=min(len(a),len(b));a=a[:n];b=b[:n];cc=sum(correlate(b[:,ch],a[:,ch],mode='full',method='fft') for ch in range(2));lags=correlation_lags(n,n);valid=np.abs(lags)<=min(24000,n//2);lags=lags[valid];cc=cc[valid]
 ea=np.r_[0,np.cumsum(np.sum(a*a,axis=1))];eb=np.r_[0,np.cumsum(np.sum(b*b,axis=1))]
 sa=np.maximum(0,-lags);sb=np.maximum(0,lags);length=n-np.abs(lags);den=np.sqrt((ea[sa+length]-ea[sa])*(eb[sb+length]-eb[sb]));corr=np.divide(cc,den,out=np.zeros_like(cc),where=den>0);ix=int(np.argmax(corr));lag=int(lags[ix]);x=a[sa[ix]:sa[ix]+length[ix]];y=b[sb[ix]:sb[ix]+length[ix]]
 return {'lag':lag,'correlation':float(corr[ix]),'overlap_samples':int(length[ix]),'rms_error':float(np.sqrt(np.mean((x-y)**2)))}
for k in ['control','fast']:
 b=np.fromfile(r/f'private/late-life-audio-{k}.f64',dtype='<f8').reshape(-1,2);entry={'all':stats(ref,b),'windows':[]}
 for start in range(0,len(ref),48000):entry['windows'].append({'seconds':start/48000,**stats(ref[start:start+48000],b[start:start+48000])})
 # Magnitude STFT similarity at matched absolute times; this ignores instantaneous waveform phase.
 _,_,za=stft(ref[:,0],fs=48000,nperseg=2048,noverlap=1536,boundary=None);_,_,zb=stft(b[:,0],fs=48000,nperseg=2048,noverlap=1536,boundary=None)
 ma=np.abs(za);mb=np.abs(zb);cos=np.sum(ma*mb,axis=0)/(np.linalg.norm(ma,axis=0)*np.linalg.norm(mb,axis=0)+1e-30)
 entry['same_time_stft_magnitude_cosine_by_second']=[float(np.mean(cos[(np.arange(len(cos))*512/48000>=t)&(np.arange(len(cos))*512/48000<t+1)])) for t in range(10)]
 out[k]=entry
(r/'results/late-life-pcm-wide-statistics.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out))
