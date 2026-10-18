#!/usr/bin/env python3
"""Run one authorized process tree with fixed limits; never auto-retry."""
import argparse, hashlib, json, os, resource, shutil, signal, subprocess, time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--record',required=True);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args()
if Path(a.record).exists():raise SystemExit('Refusing to overwrite prior execution evidence')
cmd=a.command
if cmd and cmd[0]=='--':cmd=cmd[1:]
# Each run remains single-core. Spread independent bounded jobs over at most eight
# allowed cloud cores; emulated timing is deterministic and host-clock independent.
cores=sorted(os.sched_getaffinity(0))[:8];selected_core=cores[int(hashlib.sha256(Path(a.record).name.encode()).hexdigest()[:8],16)%len(cores)]
def limit():
 os.setsid();os.sched_setaffinity(0,{selected_core});os.nice(10)
 resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3));resource.setrlimit(resource.RLIMIT_CPU,(90,90))
start=time.monotonic();log=Path(a.record).with_suffix('.log');timed=False
with log.open('wb') as f:
 child=subprocess.Popen(cmd,stdout=f,stderr=subprocess.STDOUT,preexec_fn=limit,env={**os.environ,'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1'})
 try:rc=child.wait(timeout=90)
 except subprocess.TimeoutExpired:
  timed=True;os.killpg(child.pid,signal.SIGKILL);rc=child.wait()
executable=shutil.which(cmd[0]);executable_sha=hashlib.sha256(Path(executable).read_bytes()).hexdigest() if executable else None
r={'argv':cmd,'executable_sha256':executable_sha,'wall_seconds':time.monotonic()-start,'returncode':rc,'timed_out':timed,'max_rss_kib':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,'limits':{'affinity_cores':1,'selected_cpu':selected_core,'candidate_cpu_pool':cores,'nice':10,'wall_seconds':90,'address_space_bytes':2*1024**3,'runtime_network':'not used'}}
Path(a.record).write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(rc if rc>=0 else 128-rc)
