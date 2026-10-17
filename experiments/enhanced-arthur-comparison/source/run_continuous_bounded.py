#!/usr/bin/env python3
"""Run one authorized process tree with a 600-second continuous-verification cap; never auto-retry."""
import argparse, hashlib, json, os, resource, shutil, signal, subprocess, time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--record',required=True);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
if Path(a.record).exists():raise SystemExit('Refusing to overwrite prior execution evidence')
cmd=a.command
if cmd and cmd[0]=='--':cmd=cmd[1:]
def limit():
 os.setsid();os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.nice(10)
 resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3));resource.setrlimit(resource.RLIMIT_CPU,(600,600))
executable=shutil.which(cmd[0]);executable_sha=hashlib.sha256(Path(executable).read_bytes()).hexdigest() if executable else None
start=time.monotonic();log=Path(a.record).with_suffix('.log');timed=False
with log.open('wb') as f:
 child=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,preexec_fn=limit,env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'})
 try:rc=child.wait(timeout=600)
 except subprocess.TimeoutExpired:
  timed=True;os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
r={'argv':cmd,'environment':{k:os.environ[k] for k in ['SFC_POKES','SFC_OBSERVER_OFF','SFC_UNIQUE_DESCRIPTOR','SFC_PUBLICATION_CONFIG','SFC_RESUME_STATE','SFC_SYNTHETIC_SAVE','SFC_SAVE_MAPPER','SFC_BUS_PROBE','SFC_PROFILE','SFC_ROOT_RETURN_BYTES','SFC_SA1_RETURN_BYTES','SFC_CAPTURE_STRIDE','SFC_PUBLICATION_GATE_BYTES','SFC_TRANSFER_JOB_TRACE','SFC_PHASE_CHALLENGE'] if k in os.environ},'executable_sha256':executable_sha,'wall_seconds':time.monotonic()-start,'returncode':rc,'timed_out':timed,'max_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'limits':{'affinity_cores':1,'nice':10,'wall_seconds':600,'address_space_bytes':2*1024**3,'runtime_network':'not used'}}
Path(a.record).write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(rc if rc>=0 else 128-rc)

