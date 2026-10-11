#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Intentional self-authored WMDATA read proves the alias observer sees WRAM.

Generated isolated fixture only; does not modify the provided original.
"""
import json,os,subprocess,sys,hashlib
from pathlib import Path
from workspace import ROOT,WORK,ROM_DIR,IPL,PROBE
from build_fixture import build_fixture
from core import Code,finalize_header
p=json.loads((ROOT/'profiles/chou-makaimura-jp-oam-init-publication.json').read_text());source=(ROM_DIR/'chou-makaimura-jp.sfc').read_bytes();rom,info=build_fixture(source,p,[0,0,0,0x275,0,0x30,0,0]);base=p['layout']['interface_file_offset'];needle=bytes.fromhex('9c 79 03 e2 20');at=rom.find(needle,base,base+info['interface_bytes']);assert at>=0;at+=len(needle);c=Code()
for addr,value in [(0x2181,0),(0x2182,0xf3),(0x2183,0)]:c.store(addr,value)
c.addr(0xad,0x2180);probe=c.finish();body=rom[base:base+info['interface_bytes']];body[at-base:at-base]=probe;rom[base:base+len(body)]=body;info['return_pc']+=len(probe);finalize_header(rom,'SA1 CONTRACT FIXTURE ');target=WORK/'private/port-observer-control.sfc';target.write_bytes(rom);out=WORK/'private/port-observer-control';env={**os.environ,'SFC_PUBLICATION_CONFIG':str(ROOT/'source/chou-publication-watch.txt')};cmd=[sys.executable,str(ROOT/'tools/run_bounded.py'),'--record',str(WORK/'resources/port-observer-control.json'),'--',str(PROBE),str(target),str(ROOT/'source/sa1-2m.bml'),str(IPL),'2',str(out),str(ROOT/'source/no-input.txt'),'fixture',f"{info['entry_pc']:x}",f"{info['return_pc']:x}",'1','-'];subprocess.run(cmd,env=env,check=True,stdout=subprocess.DEVNULL)
rows=[list(map(int,l.split())) for l in Path(str(out)+'.publication.tsv').read_text().splitlines()];alias=[r for r in rows if r[2]==0x7ef300 and r[4]==0 and r[5]==2];assert len(alias)==1 and alias[0][8]==1
result={'passed':True,'intentional_generated_test':'WMDATA read of watched WRAM during active bridge','expected_underlying_address':0x7ef300,'alias_events':len(alias),'event_origin_tag':2,'fixture_sha256':hashlib.sha256(rom).hexdigest(),'scope':'observer alias detection control, not a safe production operation'};(WORK/'evidence/wram-port-observer-control.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
