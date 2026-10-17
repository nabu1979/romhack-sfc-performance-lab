"""Title-specific, code-fetch-only FastROM candidate; not an SA-1 port."""
from pathlib import Path
import hashlib,json
import argparse
p=argparse.ArgumentParser(description='Build bounded code-fetch FastROM conversion for owner-supplied Japanese rev0 image.')
p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--slow-control',action='store_true',help='Diagnostic only: retain code aliases but disable fast access')
a=p.parse_args()
if a.output.exists() or a.output.with_suffix('.build.json').exists():p.error('Output or build manifest already exists; choose a new destination')
b=bytearray(a.source.read_bytes());
if a.source.resolve()==a.output.resolve():p.error('Source and output must be different files')
if hashlib.sha256(b).hexdigest()!='514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378':p.error('Expected headerless Japanese rev0 image; source SHA-256 does not match')
changes=[]
def patch(off,old,new,reason):
 assert b[off:off+len(old)]==old,(hex(off),b[off:off+len(old)].hex());assert len(old)==len(new)
 b[off:off+len(old)]=new;changes.append(dict(offset=off,before=old.hex(),after=new.hex(),reason=reason))
patch(0x1db,bytes.fromhex('8df102'),bytes.fromhex('20908c'),'Reset M8/A=1 at verified original STA: balanced JSR into padding; retain original store then enable MEMSEL')
patch(0xc90,b'\xff'*7,bytes.fromhex('8df1028d0d4260'),'STA $02F1; STA $420D; RTS in original FF padding')
for off in [0x8030,0xb1c1,0x8038,0xb212,0x803c,0xb216]:patch(off,b'\x01',b'\x81','Closed original init/culling/OAM code mirror; no data/address/RAM/logic relocation')
patch(0xff03,b'\x01',b'\x81','Task zero JML root: mirror task-zero near-call state machine; original scheduler/yield unchanged')
for off in [0x8034,0xb1cb,0xb04]:patch(off,b'\x02',b'\x82','Object dispatcher and BRK/COP continuation mirror; no direct resume-table edits; execution can save an equivalent high-bank PBR')
for off in [0x93cd,0xd8fa,0xd902,0xd921,0xd93b,0xd953,0xd962,0xd976,0xd97b,0xd9a4,0xd9b8,0xd9bd,0xe272,0x10f12,0x10fd0]:
 assert b[off-3]==0x22
 target=int.from_bytes(b[off-2:off],'little');assert 0xa3ed<=target<=0xa6aa
 patch(off,b'\x01',b'\x81','Observed real JSL to statically audited collision/terrain helper cluster; no data/layout change')
EXTRA_CALLS = [(52467, 99454, 'animation'), (53325, 99417, 'animation'), (53446, 99495, 'animation'), (53566, 99417, 'animation'), (54328, 99503, 'animation'), (55336, 99417, 'animation'), (55371, 99417, 'animation'), (55407, 99417, 'animation'), (55910, 99417, 'animation'), (57933, 99454, 'animation'), (57949, 99417, 'animation'), (58040, 99454, 'animation'), (58076, 99454, 'animation'), (58125, 99417, 'animation'), (59660, 99454, 'animation'), (59672, 99454, 'animation'), (59684, 99454, 'animation'), (59696, 99454, 'animation'), (59708, 99417, 'animation'), (59802, 99454, 'animation'), (59828, 99417, 'animation'), (68626, 99454, 'animation'), (68632, 99417, 'animation'), (69044, 99454, 'animation'), (69117, 99454, 'animation'), (69298, 99454, 'animation'), (69345, 99454, 'animation'), (69365, 99454, 'animation'), (69438, 99454, 'animation'), (69570, 99417, 'animation'), (69635, 99458, 'animation'), (70283, 99454, 'animation'), (79641, 99454, 'animation'), (79663, 99417, 'animation'), (79714, 99454, 'animation'), (79730, 99454, 'animation'), (79736, 99417, 'animation'), (80539, 99454, 'animation'), (80790, 99417, 'animation'), (84856, 99454, 'animation'), (84960, 99454, 'animation'), (85424, 99454, 'animation'), (85430, 99417, 'animation'), (85473, 99454, 'animation'), (85746, 99454, 'animation'), (85756, 99454, 'animation'), (85768, 99417, 'animation'), (85793, 99454, 'animation'), (85949, 99417, 'animation'), (86510, 99454, 'animation'), (86523, 99417, 'animation'), (87105, 99454, 'animation'), (87162, 99417, 'animation'), (87226, 99454, 'animation'), (87342, 99495, 'animation'), (91929, 99454, 'animation'), (91949, 99417, 'animation'), (91963, 99454, 'animation'), (91981, 99417, 'animation'), (92028, 99454, 'animation'), (92070, 99454, 'animation'), (92365, 99454, 'animation'), (92377, 99417, 'animation'), (92413, 99417, 'animation'), (92529, 99454, 'animation'), (92556, 99417, 'animation'), (94904, 99454, 'animation'), (94934, 99417, 'animation'), (94952, 99454, 'animation'), (94979, 99454, 'animation'), (95044, 99454, 'animation'), (95050, 99417, 'animation'), (95104, 99456, 'animation'), (118138, 99454, 'animation'), (118148, 99417, 'animation'), (118162, 99454, 'animation'), (118203, 99417, 'animation'), (118219, 99454, 'animation'), (118239, 99454, 'animation'), (118267, 99454, 'animation'), (118281, 99417, 'animation'), (118293, 99454, 'animation'), (118397, 99454, 'animation'), (118403, 99417, 'animation'), (118441, 99454, 'animation'), (118449, 99417, 'animation'), (118487, 99454, 'animation'), (118495, 99417, 'animation'), (118552, 99454, 'animation'), (118571, 99454, 'animation'), (118583, 99417, 'animation'), (118624, 99454, 'animation'), (118654, 99417, 'animation'), (52776, 100374, 'movement'), (52887, 100577, 'movement'), (53029, 100338, 'movement'), (53197, 100338, 'movement'), (55145, 100338, 'movement'), (56648, 100535, 'movement'), (58051, 100374, 'movement'), (58057, 100577, 'movement'), (58082, 100374, 'movement'), (58105, 100577, 'movement'), (69374, 100374, 'movement'), (69380, 100577, 'movement'), (69505, 100338, 'movement'), (69513, 100535, 'movement'), (69650, 100338, 'movement'), (69658, 100535, 'movement'), (85762, 100338, 'movement'), (85772, 100535, 'movement'), (92241, 100390, 'movement'), (92511, 100374, 'movement'), (92560, 100554, 'movement'), (92595, 100390, 'movement'), (95017, 100338, 'movement'), (95026, 100535, 'movement'), (118152, 100577, 'movement'), (118199, 100577, 'movement'), (118277, 100577, 'movement'), (118650, 100577, 'movement'), (53471, 102003, 'dma_descriptor'), (59832, 102003, 'dma_descriptor'), (69574, 102003, 'dma_descriptor'), (80794, 102003, 'dma_descriptor'), (85953, 102003, 'dma_descriptor'), (87346, 102003, 'dma_descriptor'), (69081, 103142, 'distance_test'), (69927, 103142, 'distance_test'), (38490, 99362, 'rng'), (38515, 99362, 'rng'), (38649, 99362, 'rng'), (84763, 99362, 'rng'), (91786, 99362, 'rng'), (96542, 99362, 'rng')]
for off,target,name in EXTRA_CALLS:
 assert b[off-3:off+1]==bytes([0x22])+target.to_bytes(3,'little')
 patch(off,b'\x01',b'\x81','Closed helper mirror: '+name)
for off in [0xff3b,0xff3f,0xff43]:
 assert b[off-3]==0x5c
 patch(off,b'\x01',b'\x81','Closed scheduler task root mirror')
if a.slow_control:patch(0xc93,bytes.fromhex('8d0d42'),bytes.fromhex('9c0d42'),'Diagnostic-only slow access control')
patch(0x7fd5,b'\x20',b'\x30','LoROM FastROM capability header')
b[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');ck=sum(b)&65535;b[0x7fdc:0x7fe0]=(ck^65535).to_bytes(2,'little')+ck.to_bytes(2,'little')
a.output.parent.mkdir(parents=True,exist_ok=True)
with a.output.open('xb') as f:f.write(b)
with a.output.with_suffix('.build.json').open('x') as f:f.write(json.dumps({'source_sha256':hashlib.sha256(a.source.read_bytes()).hexdigest(),'output_sha256':hashlib.sha256(b).hexdigest(),'slow_control':a.slow_control,'changes':changes,'checksum':ck,'scope':'Code-fetch timing only; game logic and content retained'},indent=2)+'\n')
print(hashlib.sha256(b).hexdigest())

