# SPDX-License-Identifier: GPL-3.0-only
"""Self-authored log controls, not emulator or commercial RAM data."""
import json,tempfile,unittest
from pathlib import Path
import check_ff6_natural_publication as c
class FF6Publication(unittest.TestCase):
 def run_case(self,mutation=None,pending=False):
  with tempfile.TemporaryDirectory() as td:
   prefix=Path(td)/'synthetic';rows=[]
   def add(pc,a,v,w,origin=0,depth=0,job=1,active=0):rows.append([1,pc,a,v,w,origin,depth,job,active,len(rows)+1])
   add(0xc00545,0x7e0017,0,1,2,job=0)
   for a in c.PALETTE:add(c.ROOT_STORE_PC,0x7e0000+a,0,1,active=1)
   add(c.PUBLISH_PC,c.GATE,0x81,1)
   add(c.NMI_READ_PC,c.GATE,0x81,0,depth=1)
   for a in c.PALETTE:add(c.DMA_PC,0x7e0000+a,0,0,1,1)
   add(c.CLEAR_PC,c.GATE,0,1,depth=1)
   if pending:add(c.PUBLISH_PC,c.GATE,0x81,1)
   boundary=[1,1,31,0,0,0x15e6,0,4,0x7e,0,0,0,32,0x15e8,0,6,0x7e,0,c.RETURN_PC,c.RETURN_PC]
   if mutation:mutation(rows,boundary)
   Path(str(prefix)+'.publication.tsv').write_text(''.join(' '.join(map(str,r))+'\n' for r in rows));Path(str(prefix)+'.publication-boundaries.tsv').write_text(' '.join(map(str,boundary))+'\n');Path(str(prefix)+'.observer-summary.json').write_text(json.dumps(dict(nmi_entries=1,irq_entries=0,nmi_during_bridge=0,irq_during_bridge=0,publication_jobs=1,final_job_active=False)))
   return c.audit(prefix)
 def test_valid(self):self.assertTrue(self.run_case()['passed'])
 def test_pending_final(self):self.assertTrue(self.run_case(pending=True)['passed'])
 def test_wrong_return(self):self.assertFalse(self.run_case(lambda r,b:b.__setitem__(-1,0))['passed'])
 def test_active_publish(self):self.assertFalse(self.run_case(lambda r,b:r[33].__setitem__(8,1))['passed'])
 def test_bad_dma_value(self):self.assertFalse(self.run_case(lambda r,b:r[35].__setitem__(3,1))['passed'])
 def test_missing_dma_byte(self):self.assertFalse(self.run_case(lambda r,b:r.pop(35))['passed'])
 def test_overlapping_publish(self):
  def change(r,b):q=r[33].copy();q[9]=r[34][9];r.insert(34,q)
  self.assertFalse(self.run_case(change)['passed'])
if __name__=='__main__':unittest.main()
