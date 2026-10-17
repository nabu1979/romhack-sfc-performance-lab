#!/usr/bin/env python3
"""Read-only static state comparison. Outputs metadata/hashes only; no payload bytes."""
import argparse, hashlib, json
from pathlib import Path
sha=lambda b:hashlib.sha256(b).hexdigest()
def analyze(root):
 root=Path(root); runs=root/'experiments/goemon-rev2/recovery/private/runs'; src=root/'upstream/bsnes'
 paths=['sfc/system/serialization.cpp','sfc/dsp/serialization.cpp','sfc/dsp/dsp.hpp','sfc/dsp/SPC_DSP.h','sfc/dsp/SPC_DSP.cpp','sfc/controller/controller.cpp','sfc/expansion/expansion.cpp']
 evidence={p:sha((src/p).read_bytes()) for p in paths}
 manifest=root/'experiments/goemon-rev2/recovery/source/manifest.bml'
 assert 'board: LOROM' in manifest.read_text() and 'size=0x100000' in manifest.read_text()
 states={n:(runs/f'stage9-escape-{n}.state').read_bytes() for n in ('source','control','fast')}
 for n,b in states.items():
  assert b[:4]==b'BST1' and int.from_bytes(b[4:8],'little')==len(b)==287612
  assert b[8:24].rstrip(b'\0')==b'115.1'
  assert b[536]==1 and b[537]==0, 'Requires synchronized, normal PPU state'
 # Plain LOROM has no serialized coprocessors. Controller/expansion serializers empty.
 # DSP is final payload: uint8 apuram[65536], int16 samplebuffer[8192], int64 clock,
 # unsigned char SPC_DSP::state_size[640]. Synchronized state has no thread stacks.
 sizes={'apuram':65536,'samplebuffer':8192*2,'clock':8,'dsp_internal':640}
 length=len(states['source']); offset=length-sum(sizes.values()); end=offset+65536
 assert offset==205044 and offset+sum(sizes.values())==length
 a=states['source'][offset:end];b=states['fast'][offset:end]
 differences=[i for i in range(65536) if a[i]!=b[i]]
 equal_start=max(differences)+1 if differences else 0
 dsp_start=length-640
 out={'method':'Static extraction using pinned serializer layout; no emulation or accepted-write tracing','source_sha256':evidence,'manifest_sha256':sha(manifest.read_bytes()),'serializer_version':'115.1','synchronized':True,'fast_ppu':False,'state_size_bytes':length,'layout_sizes_bytes':sizes,'dsp_total_bytes':sum(sizes.values()),'apuram_offset_decimal':offset,'apuram_offset_hex':hex(offset),'apuram_end_exclusive':end,'layout_end_check':offset+sum(sizes.values()),'state_sha256':{n:sha(v) for n,v in states.items()},'source_control_state_equal':states['source']==states['control'],'source_fast_apuram_difference_count':len(differences),'source_fast_apuram_difference_addresses':[f'0x{i:04X}' for i in differences],'equal_apuram_range':{'start_inclusive':f'0x{equal_start:04X}','end_exclusive':'0x10000','length_bytes':65536-equal_start,'source_sha256':sha(a[equal_start:]),'fast_sha256':sha(b[equal_start:]),'equal':a[equal_start:]==b[equal_start:]},'dsp_register_difference_addresses':[f'0x{i:02X}' for i in range(128) if states['source'][dsp_start+i]!=states['fast'][dsp_start+i]],'limitations':['Final synchronized states only; does not reconstruct accepted APU writes or prove complete upload payload equality.','Low APURAM differing-address roles are unidentified; do not assume all are harmless playback state.','DSP register/internal-state differences may reflect playback phase; audible equivalence was not tested.','Offset deduction requires this plain LOROM, synchronized serializer, normal PPU, no coprocessors, and empty controller/expansion serializers. Re-audit layout for other builds.'],'source_basis':{'system':'System::serialize header: signature4 + size4 + version16 + description512 + synchronize1 + fastPPU1. serializeAll orders CPU,SMP,PPU,DSP; synchronized states omit stacks.','dsp':'DSP::serialize writes APURAM, samplebuffer, clock, then SPC_DSP state. dsp.hpp supplies array/types; SPC_DSP.h supplies state_size=640. SPC_DSP::copy_state starts with 128 DSP registers.','tail':'No cartridge coprocessors in plain LOROM manifest; ControllerPort::serialize and ExpansionPort::serialize are empty.'}}
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('validation_root');a=p.parse_args();print(json.dumps(analyze(a.validation_root),indent=2))
