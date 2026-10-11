#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""S-CPU owns invalidation; original continuation owns publication.

Only a reviewed level-gate word is supported. No DMA/WRAM port is borrowed.
This is a partial-order mechanism, not an automatic interrupt-safety proof.
"""
from core import require

def validate_publication(p):
 q=p['publication'];require(q['kind']=='invalidate-word-external-continuation','unknown publication mechanism')
 require(q['width']==2 and q['value']==0,'only native word invalidation supported')
 require(q['ready_is_ack'] is False and q['publish_in_wrapper'] is False,'wrapper must not republish a level gate')
 require(q['copy_strategy']=='cpu16' and q['completion']=='polling','foreground IRQ-safe ownership strategy required')
 require('dynamic_transfer' not in p,'combined publication and dynamic ownership not yet admitted')
 require(p['abi']['entry_d']==0 and p['abi']['entry_dbr']==0,'original low-WRAM STZ adapter needs D0/DBR0')
 start=q['wram_offset'];require(0<=start<0x1fff,'word gate outside low WRAM')
 require(not p['transfers']['inputs'],'this first publication adapter has no shared input snapshot')
 require(len(q['expected_output_sha256'])==64 and all(c in '0123456789abcdef' for c in q['expected_output_sha256']),'constant output digest required')
 require(q['allowed_publish_pcs'] and q['scpu_stack_exclusion_ranges'],'continuation and hardware stack audit required')
 for t in p['transfers']['outputs']:
  for x,y in q['scpu_stack_exclusion_ranges']:
   require(t['wram_offset']+t['bytes']<=x or t['wram_offset']>=y,'copyback overlaps interrupt stack reservation')
  require(t['method']=='cpu16','publication bridge cannot borrow DMA/WRAM port')
  require(t['wram_offset']+t['bytes']<=start or t['wram_offset']>=start+2,'worker copyback overlaps SCPU-owned gate')
 require(q['external_consumer_audit']=='required','interrupt consumers must be explicitly audited')

def emit_invalidation(c,p):
 q=p['publication'];c.emit(0xc2,0x20).addr(0x9c,q['wram_offset']).emit(0xe2,0x20)
