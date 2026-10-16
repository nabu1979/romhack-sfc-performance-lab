from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parent
b=bytearray((R/'private/fastrom-v4.sfc').read_bytes());assert hashlib.sha256(b).hexdigest()=='0578e768cde69530e3c4d53f8cd0a75209461c5b3d99b33db6e4b9c9dfdff5fa'
changes=[]
for name,group in json.loads((R/'audits/bank-mirrors/closed-helper-census.json').read_text()).items():
 for site in group['callsites']:
  off=int(site['bank_byte_file_offset'],16);target=int(site['target'],16)
  assert b[off-3:off+1]==bytes([0x22])+target.to_bytes(3,'little')
  b[off]=0x81;changes.append({'offset':off,'target':target,'reason':name})
for off in [0xff3b,0xff3f,0xff43]:
 assert b[off]==1 and b[off-3]==0x5c;b[off]=0x81;changes.append({'offset':off,'reason':'closed scheduler task root'})
b[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');ck=sum(b)&65535;b[0x7fdc:0x7fe0]=(ck^65535).to_bytes(2,'little')+ck.to_bytes(2,'little')
(R/'private/fastrom-v5.sfc').write_bytes(b)
(R/'private/fastrom-v5.json').write_text(json.dumps({'sha256':hashlib.sha256(b).hexdigest(),'changes':changes,'scope':'audited closed helpers and three scheduler roots added; experimental'},indent=2)+'\n')
print(hashlib.sha256(b).hexdigest(),len(changes))
b[0xc93:0xc96]=bytes.fromhex('9c0d42');b[0x7fdc:0x7fe0]=bytes.fromhex('ffff0000');ck=sum(b)&65535;b[0x7fdc:0x7fe0]=(ck^65535).to_bytes(2,'little')+ck.to_bytes(2,'little');(R/'private/fastrom-v5-slow-control.sfc').write_bytes(b)
