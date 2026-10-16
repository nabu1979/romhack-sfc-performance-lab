#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Bind a real owner-source unittest run to the final code and ROM hashes."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
R=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def source_hashes():
    files=list((R/'tools').glob('*.py'))+[p for p in (R/'source').rglob('*') if p.is_file()]
    return {str(p.relative_to(R)):digest(p) for p in sorted(files)}
def run(source,rom,prefix):
    before=source_hashes();env=os.environ.copy()
    for k in ['SFC_OWNER_SOURCE','SFC_SOURCE_ROM','SFC_OWNER_ROM']:env[k]=str(source.resolve())
    command=[sys.executable,'-m','unittest','discover','-s',str(R/'tools'),'-p','test_*.py']
    result=subprocess.run(command,capture_output=True,text=True,env=env)
    log=result.stdout+result.stderr;Path(str(prefix)+'.log').write_text(log)
    assert result.returncode==0 and log.rstrip().endswith('OK') and 'skipped=' not in log,log
    assert before==source_hashes(),'Source changed during tests'
    count=re.search(r'Ran (\d+) tests',log);assert count
    report={'schema':1,'command':'python3 -m unittest discover -s tools -p test_*.py','returncode':0,'passed':int(count[1]),'skipped':0,'source_rom_sha256':digest(source),'target_rom_sha256':digest(rom),'log_sha256':hashlib.sha256(log.encode()).hexdigest(),'source_hashes':before}
    Path(str(prefix)+'.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'passed':report['passed'],'target_rom_sha256':report['target_rom_sha256']}))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ['source','rom','prefix']:p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();run(a.source,a.rom,a.prefix)
