"""Title-specific, code-fetch-only FastROM candidate; not an SA-1 port."""
from pathlib import Path
import hashlib,json
R=Path(__file__).resolve().parent
b=bytearray((R/'private/source.sfc').read_bytes());assert hashlib.sha256(b).hexdigest()=='514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378'
changes=[]
def patch(off,old,new,reason):
 assert b[off:off+len(old)]==old,(hex(off),b[off:off+len(old)].hex());assert len(old)==len(new)
 b[off:off+len(old)]=new;changes.append(dict(offset=off,before=old.hex(),after=new.hex(),reason=reason))
patch(0x1db,bytes.fromhex('8df102'),bytes.fromhex('20908c'),'Reset M8/A=1 at verified original STA: balanced JSR into padding; retain original store then enable MEMSEL')
patch(0xc90,b'\xff'*7,bytes.fromhex('8df1028d0d4260'),'STA $02F1; STA $420D; RTS in original FF padding')
for off in [0x8030,0xb1c1,0x8038,0xb212,0x803c,0xb216]:patch(off,b'\x01',b'\x81','Closed original init/culling/OAM code mirror; no data/address/RAM/logic relocation')
patch(0xff03,b'\x01',b'\x81','Task zero JML root: mirror task-zero near-call state machine; original scheduler/yield unchanged')
for off in [0x8034,0xb1cb,0xb04]:patch(off,b'\x02',b'\x82','Object dispatcher and BRK/COP continuation mirror; saved handler PBR data unchanged')
for off in [0x93cd,0xd8fa,0xd902,0xd921,0xd93b,0xd953,0xd962,0xd976,0xd97b,0xd9a4,0xd9b8,0xd9bd,0xe272,0x10f12,0x10fd0]:
 assert b[off-3]==0x22
 target=int.from_bytes(b[off-2:off],'little');assert 0xa3ed<=target<=0xa6aa
 patch(off,b'\x01',b'\x81','Observed real JSL to statically audited collision/terrain helper cluster; no data/layout change')
patch(0x7fd5,b'\x20',b'\x30','LoROM FastROM capability header')
b[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');ck=sum(b)&65535;b[0x7fdc:0x7fe0]=(ck^65535).to_bytes(2,'little')+ck.to_bytes(2,'little')
p=R/'private/fastrom-v4.sfc';p.write_bytes(b)
(R/'private/fastrom-v4.json').write_text(json.dumps({'source_sha256':'514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378','candidate_sha256':hashlib.sha256(b).hexdigest(),'changes':changes,'checksum':ck,'scope':'experimental bounded code-mirror candidate, no release claim'},indent=2)+'\n')
print(hashlib.sha256(b).hexdigest())
