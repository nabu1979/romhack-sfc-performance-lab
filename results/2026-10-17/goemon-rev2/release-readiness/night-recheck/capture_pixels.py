#!/usr/bin/env python3
"""Exact RGB pixel comparison of private PPM captures. Emits no image data."""
from pathlib import Path
import json,sys
import numpy as np
from PIL import Image
p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent;rr={}
for t in [6,196]:
 a,b=[np.array(Image.open(p/f'frame{t}-{n}.ppm')) for n in ['source','fast']];y,x=np.nonzero(np.any(a!=b,axis=2));rr[str(t)]={'different_output_pixels':len(x),'bbox_inclusive':[int(x.min()),int(y.min()),int(x.max()),int(y.max())] if len(x) else None,'source_colors':np.unique(a[y,x],axis=0).tolist(),'fast_colors':np.unique(b[y,x],axis=0).tolist()}
(p/'capture-pixels.json').write_text(json.dumps(rr,indent=2)+'\n')
