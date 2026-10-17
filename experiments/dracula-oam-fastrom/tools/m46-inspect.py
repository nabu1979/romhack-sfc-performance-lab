from PIL import Image
from pathlib import Path
import struct,sys
ns=sys.argv[2:];im=Image.new('RGB',(512*len(ns),464))
for i,n in enumerate(ns):
 im.paste(Image.open('private/'+n+'.ppm'),(512*i,0))
 b=Path('private/'+n+'.lowram').read_bytes()[-8192:];print(n,*(struct.unpack_from('<H',b,o)[0] for o in [0x54a,0x54e,0x13f4,0x86]))
im.save('private/m46-'+sys.argv[1]+'.png')
