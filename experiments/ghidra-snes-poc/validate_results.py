#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate evidence structure, positive controls and the observed mismatch."""
import json,sys
from pathlib import Path
r=Path(sys.argv[1]); c=json.loads((r/'context-results-valid.json').read_text());m=json.loads((r/'map-results-valid.json').read_text())
assert c['language']=='65816:LE:24:snes'
rows=c['cases'];assert len(rows)==4
assert [x['context_register'] for x in rows]==['80000000','c0000000','80000000','c0000000']
assert all(x['step_ok'] and x['length']==3 for x in rows)
assert [x['expected_czn'] for x in rows]==[1,3,1,3]
assert [x['observed_czn'] for x in rows]==[3,128,1,3]
assert [x['matches'] for x in rows]==[False,False,True,True]
assert m['format']=='SNES ROM Loader';assert len(m['blocks'])==5
sites={x['address']:x for x in m['sites']}
assert sites['c00000']['byte']==0x78
summary={'evidence_valid':True,'semantic_conformance':False,'cpy_width_mismatch_reproduced':True,'cpx_controls_match':True,'correct_context_fields_verified':True,'snes_header_loader_recognized':True,'rom_primary_byte_matches':True,'rom_bank00_alias_byte':sites['008000'].get('byte'),'full_snes_emulation_claimed':False,'commercial_rom_analyzed':False}
print(json.dumps(summary,indent=2))
