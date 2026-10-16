#!/usr/bin/env python3
"""Reference, boundaries, observed read coverage and real bsnes gather tests."""
from pathlib import Path
import argparse, hashlib, json, os, statistics, subprocess, sys, time
from chou_gather import *

HERE = Path(__file__).resolve().parent
SOURCE_SHA = '514cfb608ef9107739795623973f18ff3aea48eb6c7509e63f957edd10e52378'

def word(mem, p, v):
    mem[p:p+2] = v.to_bytes(2, 'little')

def synthetic():
    w = bytearray(0x20000)
    def set_frame(p=RECORD_BASE, frame=0x4000, n=1):
        word(w, p+10, frame); word(w, p+12, 0); word(w, frame, n)
    set_frame()
    result = [('empty', bytes(w), True, 0, {})]
    w[RECORD_BASE] = 1
    result.append(('arthur_only', bytes(w), True, 0, {}))
    w[RECORD_BASE] = 0
    w[COUNT_BASE] = 1; word(w, LIST_BASE, RECORD_BASE+RECORD_BYTES)
    set_frame(RECORD_BASE+RECORD_BYTES)
    result.append(('single_list', bytes(w), True, 0, {}))
    for name, ptr in [('bad_record_low',0x043B),('bad_record_high',0x1171),('bad_record_stride',0x047E)]:
        m=bytearray(w);word(m,LIST_BASE,ptr);result.append((name,bytes(m),False,2,{}))
    m=bytearray(w);m[COUNT_BASE]=49;result.append(('bad_list_count',bytes(m),False,1,{}))
    for name, ptr, n, err in [('bad_header',0xFFFF,1,3),('zero_count',0x4000,0,4),
                             ('large_count',0x4000,500,5),('frame_wrap',0xFFFE,1,6),
                             ('exact_bank_end',0xFFF6,1,0)]:
        m=bytearray(w);word(m,RECORD_BASE+RECORD_BYTES+10,ptr)
        if ptr < 0xFFFF:word(m,ptr,n)
        result.append((name,bytes(m),err==0,err,{}))
    m=bytearray(w);m[COUNT_BASE]=2;word(m,LIST_BASE+2,RECORD_BASE+RECORD_BYTES)
    result.append(('descriptor_budget',bytes(m),False,7,{'max_descriptors':2}))
    result.append(('exact_byte_budget',bytes(m),True,0,{'byte_budget':150}))
    result.append(('byte_budget',bytes(m),False,8,{'byte_budget':149}))
    result.append(('reserved_budget',bytes(m),False,8,{'byte_budget':4000,'reserved_bytes':3851}))
    # Word header high byte must affect size; the original OAM load is M16.
    m=bytearray(w);word(m,0x4000,0x100)
    result.append(('word_count',bytes(m),True,0,{}))
    # Original frame address sum is explicitly modulo 65536.
    m=bytearray(w);word(m,RECORD_BASE+RECORD_BYTES+10,0xF000)
    word(m,RECORD_BASE+RECORD_BYTES+12,0x5000)
    result.append(('frame_pointer_sum_wrap',bytes(m),True,0,{}))
    # Exact descriptor capacity succeeds; the next object fails safely.
    m=bytearray(w);m[COUNT_BASE]=32
    for k in range(32):word(m,LIST_BASE+2*k,RECORD_BASE+RECORD_BYTES)
    result.append(('exact_descriptor_capacity',bytes(m),True,0,{}))
    m[COUNT_BASE]=33;word(m,LIST_BASE+64,RECORD_BASE+RECORD_BYTES)
    result.append(('over_descriptor_capacity',bytes(m),False,7,{}))
    # Maximum legal source record. New list counts in every group are bounded.
    m=bytearray(w);word(m,LIST_BASE,RECORD_LAST);word(m,RECORD_LAST+10,0x4000)
    result.append(('last_record',bytes(m),True,0,{}))
    # Optional lower-frame bound excludes worker-mutated low-BW-RAM aliases.
    for name, frame, minimum, success, error in [
            ('minimum_just_below',0x1FFF,0x2000,False,9),
            ('minimum_exact',0x2000,0x2000,True,0),
            ('minimum_just_above',0x2001,0x2000,True,0),
            ('minimum_list_alias',0x13E1,0x2000,False,9),
            ('minimum_default_low_allowed',0x1800,0,True,0),
            ('minimum_custom_boundary',0x2000,0x2001,False,9)]:
        m=bytearray(w);word(m,RECORD_BASE+RECORD_BYTES+10,frame);word(m,frame,1)
        result.append((name,bytes(m),success,error,{'minimum_frame_address':minimum}))
    # Reject a second object's bad frame after one private descriptor pair has
    # been formed; public count/total are still reset and WRAM remains intact.
    m=bytearray(w);m[RECORD_BASE]=1;word(m,RECORD_BASE+10,0x4000)
    word(m,RECORD_BASE+RECORD_BYTES+10,0x13E1);word(m,0x13E1,1)
    result.append(('minimum_after_valid_record',bytes(m),False,9,{'minimum_frame_address':0x2000}))
    return result


def natural():
    cases=[]
    for i in range(30):
        stem=ROOT/'private/runs'/f'cull-oam-capture30.case{i}'
        before=Path(str(stem)+'.input').read_bytes()
        after=Path(str(stem)+'.output').read_bytes()
        wram=oam_input_from_capture(before,after)
        manifest=reference_gather(wram)
        assert manifest.success, (i, manifest)
        for ptr, _ in manifest.descriptors[::2]:
            assert before[ptr+10:ptr+14] == after[ptr+10:ptr+14], (i, hex(ptr))
        cases.append((f'natural_{i:02}',bytes(wram),True,0,{}))
    return cases


def verify_read_coverage(cases):
    report=[]
    for i, (_, mem, _, _, options) in enumerate(cases):
        r=reference_gather(mem,**options)
        covered=set()
        for a,n in tuple(r.descriptors)+FIXED_RANGES:covered.update(range(a,a+n))
        missing=set()
        for line in (ROOT/'private/runs'/f'cull-oam-capture30.case{i}.bus.tsv').read_text().splitlines():
            pc,a,v,write=map(int,line.split())
            if not 0x0185BB <= pc <= 0x0187DA or write:continue
            bank,low=a>>16,a&0xffff
            if bank==0x7E or bank<0x40 and low<0x2000:
                if 0x100<=low<0x200:continue  # original return-stack reads
                if low not in covered:missing.add(low)
        assert not missing,(i,[hex(x)for x in sorted(missing)])
        report.append({'case':i,'all_observed_nonstack_oam_wram_reads_covered':True,
                       'descriptors':r.count,'dynamic_bytes':r.total_bytes,
                       'with_recommended_fixed_bytes':r.total_bytes+FIXED_BYTES})
    return report


def build_fixture(options, dest):
    src=(ROOT/'private/source.sfc').read_bytes()
    assert hashlib.sha256(src).hexdigest()==SOURCE_SHA
    gather,meta=build_gather(base=0x9000,**options)
    c=Code().emit(0x78,0x18,0xFB,0xD8,0xC2,0x30).imm(0xA2,0x1FFF,2).emit(0x9A)
    c.imm(0xA9,0,2).emit(0x5B,0xE2,0x20,0x48,0xAB)
    for addr,value in [(0x4200,0),(0x420B,0),(0x420C,0),(0x2200,0x20),
                       (0x2201,0),(0x2229,0xFF)]:c.store(addr,value)
    c.addr(0x20,0x9000).emit(0xDB)
    boot=c.finish();rom=bytearray(src)+bytearray([255])*len(src)
    rom[:4]=bytes.fromhex('5c008020');rom[0x7FFC:0x7FFE]=bytes.fromhex('0080')
    rom[0x100000:0x100000+len(boot)]=boot
    rom[0x101000:0x101000+len(gather)]=gather
    from core import finalize_header
    finalize_header(rom,'CHOU GATHER TEST     ')
    dest.write_bytes(rom)
    success_rts=meta['labels']['chou_gather_failure']-1
    failure_rts=meta['labels']['chou_gather_record']-1
    meta['return_pcs']=[0x209000+success_rts,0x209000+failure_rts]
    return meta


def run_bsnes(cases):
    run_dir=HERE/f'runs_{time.time_ns()}_{os.getpid()}';run_dir.mkdir()
    results=[]
    for name,mem,success,error,options in cases:
        stem=run_dir/name
        ref=reference_gather(mem,**options)
        rom=stem.with_suffix('.sfc');meta=build_fixture(options,rom)
        stem.with_suffix('.input').write_bytes(mem)
        stem.with_suffix('.regs').write_text('0 0 0 8191 0 52 0 0\n')
        env={**os.environ,'SFC_ROOT_RETURN_BYTES':'2'}
        cmd=[sys.executable,str(ROOT/'repo/experiments/sa1-profile-runtime/tools/run_bounded.py'),
             '--record',str(stem)+'.resource.json','--',str(ROOT/'private/chou-probe-fast'),
             str(rom),str(ROOT/'repo/experiments/sa1-profile-runtime/source/sa1-2m.bml'),
             str(ROOT/'private/ipl.rom'),'2',str(stem),str(ROOT/'private/idle.txt'),
             'fixture','209000',','.join(f'{v:x}'for v in meta['return_pcs']),'1',str(stem)]
        completed=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        if completed.returncode:raise AssertionError((name,completed.stdout,Path(str(stem)+'.resource.log').read_text()))
        iram=Path(str(stem)+'.final.iram').read_bytes()
        regs=json.loads(Path(str(stem)+'.case0.json').read_text())
        actual_count=int.from_bytes(iram[0x220:0x222],'little')
        actual_bytes=int.from_bytes(iram[0x222:0x224],'little')
        actual_status=int.from_bytes(iram[0x232:0x234],'little')
        carry=bool(regs['exit'][5]&1)
        assert (actual_count,actual_bytes,actual_status,not carry)==(ref.count,ref.total_bytes,ref.error,ref.success),(name,actual_count,actual_bytes,actual_status,carry,ref)
        assert iram[0x280:0x280+ref.count*4]==ref.packed(),name
        # Fixture poisons all I-RAM, so detect accidental accesses to reserved
        # mailbox/stack/code regions. Only gather scratch and descriptors vary.
        changed=[p for p,v in enumerate(iram) if v!=0xA5]
        assert all(0x220<=p<0x234 or 0x280<=p<0x400 for p in changed),(name,changed)
        out=Path(str(stem)+'.case0.output').read_bytes()
        before=Path(str(stem)+'.case0.input').read_bytes()
        # Return stack stores are caller-owned, never game scratch stores.
        assert all(a==b or 0x1FF0<=p<0x2000 for p,(a,b) in enumerate(zip(before,out))),name
        for line in Path(str(stem)+'.case0.bus.tsv').read_text().splitlines():
            _,addr,_,write=map(int,line.split())
            if write:assert (0x3220<=addr<0x3234 or 0x3280<=addr<0x3400 or 0x1FF0<=addr<0x2000),(name,hex(addr))
        results.append({'name':name,'success':not carry,'status':actual_status,
                        'descriptors':actual_count,'dynamic_bytes':actual_bytes,
                        'master_clocks':regs['cycles'],'generated_bytes':meta['bytes'],
                        'options':options, 'evidence_stem':str(stem),
                        'iram_and_game_memory_write_bounds_verified':True})
        print(json.dumps(results[-1]),flush=True)
    return results


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--bsnes',action='store_true')
    parser.add_argument('--limit',type=int)
    parser.add_argument('--guard-boundaries-only',action='store_true')
    parser.add_argument('--guarded-natural-only',action='store_true')
    a=parser.parse_args()
    if a.guard_boundaries_only and a.guarded_natural_only:
        parser.error('Choose only one narrowed emulator case set')
    nc=natural();sc=synthetic()
    guarded=[(name+'_min2000',mem,success,error,{'minimum_frame_address':0x2000})
             for name,mem,success,error,_ in nc]
    cases=nc+sc+guarded
    for invalid in (-1,0x10000,1.5):
        for fn in (lambda:build_gather(minimum_frame_address=invalid),
                   lambda:reference_gather(nc[0][1],minimum_frame_address=invalid)):
            try:fn()
            except ValueError:pass
            else:raise AssertionError(('invalid minimum admitted',invalid))
    for name,mem,success,error,opts in cases:
        r=reference_gather(mem,**opts)
        assert (r.success,r.error)==(success,error),(name,r)
        assert r.count<=opts.get('max_descriptors',64)
        assert r.total_bytes+opts.get('reserved_bytes',0)<=opts.get('byte_budget',4000)
    report={'source_sha256':SOURCE_SHA,'reference_natural_cases':len(nc),
            'reference_synthetic_cases':len(sc),'reference_guarded_natural_cases':len(guarded),
            'fixed_bytes':FIXED_BYTES,
            'coverage':verify_read_coverage(nc),'synthetic':[{'name':n,'success':s,'error':e,'options':o}for n,_,s,e,o in sc]}
    if a.bsnes:
        selected=([c for c in sc if c[0].startswith('minimum_')] if a.guard_boundaries_only
                  else guarded if a.guarded_natural_only else cases)
        report['bsnes']=run_bsnes(selected[:a.limit] if a.limit else selected)
    filename=('bsnes-guard-boundaries-report.json' if a.guard_boundaries_only else
              'bsnes-guarded-natural-report.json' if a.guarded_natural_only else
              'bsnes-results.json') if a.bsnes else 'reference-results.json'
    (HERE/filename).write_text(json.dumps(report,indent=2)+'\n')
    print('PASS',len(nc),'natural +',len(sc),'synthetic +',len(guarded),'minimum-guarded natural reference cases; observed OAM read coverage 30/30')
if __name__=='__main__':main()
