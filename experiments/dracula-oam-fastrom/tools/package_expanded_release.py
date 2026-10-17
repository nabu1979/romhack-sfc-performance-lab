import hashlib,json,zipfile
from pathlib import Path
from build_patch import build
root=Path(__file__).resolve().parents[1];out=root/'delivery-expanded';out.mkdir(exist_ok=True)
assert json.loads((root/'results/verification-scope.json').read_text())['status']=='completed', 'Expanded verification is still pending'
s=(root/'private/original.sfc').read_bytes();f=build(s);assert f==(root/'private/fast.sfc').read_bytes()
patch=bytearray(b'PATCH');i=0
while i<len(s):
 if s[i]==f[i]:i+=1;continue
 start=i
 while i<len(s) and s[i]!=f[i] and i-start<65535:i+=1
 patch+=start.to_bytes(3,'big')+(i-start).to_bytes(2,'big')+f[start:i]
patch+=b'EOF'
# Independent IPS roundtrip.
r=bytearray(s);i=5
while patch[i:i+3]!=b'EOF':
 a=int.from_bytes(patch[i:i+3],'big');n=int.from_bytes(patch[i+3:i+5],'big');i+=5;assert n;r[a:a+n]=patch[i:i+n];i+=n
assert bytes(r)==f
(out/'Akumajou-Dracula-JP-OAM-FastROM-v0.1.ips').write_bytes(patch)
for private in [True,False]:
 name='Akumajou-Dracula-JP-OAM-FastROM-v0.1-expanded-validation-'+('private-playable' if private else 'patch-only')+'.zip'
 with zipfile.ZipFile(out/name,'w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('README-ja.txt',(root/'README-ja.txt').read_text() if private else 'パッチ専用ZIPです。ROMは含みません。原ROMを保持し、対象SHAを確認してIPSを適用するか、python3 build_patch.py ORIGINAL.sfc OUTPUT.sfc を実行してください。\n\n'+(root/'README-ja.txt').read_text().replace('同梱の .sfc','パッチ適用後の .sfc').replace('このROM入りZIPは本人専用です。公開・再配布用ではありません。','このZIPにROMは含まれません。生成したROMは本人専用です。'))
  z.writestr('Akumajou-Dracula-JP-OAM-FastROM-v0.1.ips',patch)
  z.write(root/'tools/build_patch.py','build_patch.py')
  z.write(root/'TECHNICAL.md','TECHNICAL.md')
  z.write(root/'EXPANDED-VALIDATION.md','EXPANDED-VALIDATION.md')
  z.write(root/'results/verification-scope.json','verification-scope.json')
  if private:z.writestr('Akumajou Dracula (Japan) - OAM FastROM v0.1.sfc',f)
for p in out.glob('*.zip'):
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None
  if 'patch-only' in p.name:assert not any(n.endswith(('.sfc','.smc','.state')) for n in z.namelist())
manifest={p.name:{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.iterdir() if p.suffix in ('.zip','.ips')}
(root/'results/expanded-delivery-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
