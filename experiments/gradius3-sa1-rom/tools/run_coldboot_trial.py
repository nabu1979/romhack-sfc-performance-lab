#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run one private cold-boot/continuation trial in the bounded emulator."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
for n in ['probe','rom','manifest','ipl','input','output']:p.add_argument('--'+n,type=Path,required=True)
p.add_argument('--frames',type=int,required=True);p.add_argument('--state',type=Path);p.add_argument('--observer-off',action='store_true');a=p.parse_args()
a.output.parent.mkdir(parents=True,exist_ok=True)
record=Path(str(a.output)+'.inputs.json')
if record.exists():raise SystemExit('Refusing to overwrite evidence')
paths=[a.probe,a.rom,a.manifest,a.ipl,a.input]+([a.state] if a.state else [])
record.write_text(json.dumps({'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'frames':a.frames,'observer_off':a.observer_off,'fast_guarded':bool(os.environ.get('SFC_FAST_GUARDED')),'diagnostic_transition':bool(os.environ.get('SFC_DIAGNOSTIC_TRANSITION')),'assisted_player_death_inhibition':bool(os.environ.get('SFC_ASSIST_INVULN')),'automatic_option_controller':bool(os.environ.get('SFC_AUTO_OPTIONS'))},indent=2)+'\n')
cmd=[str(a.probe.resolve()),str(a.rom.resolve()),str(a.manifest.resolve()),str(a.ipl.resolve()),str(a.frames),str(a.output.resolve()),str(a.input.resolve())]+([str(a.state.resolve())] if a.state else [])
env=os.environ.copy()
if a.observer_off:env['SFC_OBSERVER_OFF']='1'
subprocess.run([sys.executable,str(Path(__file__).with_name('run_bounded.py')),'--record',str(a.output)+'.resources.json','--',*cmd],env=env,check=True)


