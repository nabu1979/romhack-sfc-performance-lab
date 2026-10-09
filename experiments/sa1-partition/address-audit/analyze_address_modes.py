#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Finite, non-emulating address audit of two completed Gradius III jobs.

Read-only private inputs. Output contains only aggregate counts/static site IDs,
never ROM bytes, instruction operands, raw trace registers, or loaded values.
Run through ../run_bounded.py. No network or third-party packages are used.
"""
import argparse, collections, hashlib, json, re
from pathlib import Path

DIRECT = {'dp','dp_x','dp_y'}
INDIRECT = {'dp_ind','dp_ind_x','dp_ind_y','dp_ind_long','dp_ind_long_y','sr_ind_y'}
DB_MODES = {'abs','abs_x','abs_y','dp_ind','dp_ind_x','dp_ind_y','sr_ind_y'}
LONG_MODES = {'abs_long','abs_long_x'}
CONTROL = {0x6c:('JMP','abs_ind'),0x7c:('JMP','abs_ind_x'),0xdc:('JML','abs_ind_long'),0xfc:('JSR','abs_ind_x')}
SPECIAL = {0x00:'BRK',0x02:'COP',0x08:'PHP',0x0b:'PHD',0x1b:'TCS',0x20:'JSR',0x22:'JSL',0x28:'PLP',0x2b:'PLD',0x3b:'TSC',0x40:'RTI',0x44:'MVP',0x48:'PHA',0x4b:'PHK',0x4c:'JMP',0x54:'MVN',0x5a:'PHY',0x5b:'TCD',0x5c:'JML',0x60:'RTS',0x62:'PER',0x68:'PLA',0x6b:'RTL',0x7a:'PLY',0x7b:'TDC',0x8b:'PHB',0x9a:'TXS',0xab:'PLB',0xba:'TSX',0xc2:'REP',0xd4:'PEI',0xda:'PHX',0xe2:'SEP',0xf4:'PEA',0xfa:'PLX',0xfb:'XCE'}
BRANCHES={0x10,0x30,0x50,0x70,0x90,0xb0,0xd0,0xf0,0x80,0x82}

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def pcid(s): return f"{(s['regs']['pbr']<<16)|s['regs']['pc']:06x}"
def ranges(values):
    out=[]
    for value in sorted(values):
        if out and out[-1][1]+1==value:out[-1][1]=value
        else:out.append([value,value])
    return [[f'{x:06x}',f'{y:06x}'] for x,y in out]
def wram_offset(addr):
    b,a=addr>>16,addr&65535
    if b in (0x7e,0x7f):return addr-0x7e0000
    if b&127<64 and a<0x2000:return a
    return None

def domain(addr):
    if wram_offset(addr) is not None:return 'WRAM'
    b,a=addr>>16,addr&65535
    if b&127<64 and (0x2100<=a<=0x21ff or a in (0x4016,0x4017) or 0x4200<=a<=0x421f or 0x4300<=a<=0x437f):return 'SCPU_MMIO'
    if a>=0x8000 and b not in (0x7e,0x7f):return 'ROM'
    return 'OTHER_UNCLASSIFIED'

def sa1_bw_offset(addr):
    b,a=addr>>16,addr&65535
    if b&127<64 and 0x6000<=a<0x8000:return a-0x6000 # CBM=0, linear window
    if 0x40<=b<0x60:return addr-0x400000
    return None

def dpaddr(reg,operand,index=0):
    if reg['e'] and not reg['d']&255:return reg['d']&0xff00 | (operand+index)&255
    return (reg['d']+operand+index)&65535

class Agg:
    def __init__(self):
        self.n=0;self.sites=set();self.reads=0;self.writes=0;self.domains=collections.Counter();self.flags=collections.Counter()
    def add(self,site,events=(),flags=()):
        self.n+=1;self.sites.add(site)
        for e in events:
            self.reads+=not e['write'];self.writes+=e['write'];self.domains[domain(e['addr'])]+=1
        self.flags.update(flags)
    def view(self):return {'instructions':self.n,'static_sites':len(self.sites),'data_read_bytes':self.reads,'data_write_bytes':self.writes,'data_domains':dict(sorted(self.domains.items())),'classifications':dict(sorted(self.flags.items()))}

def main():
    ap=argparse.ArgumentParser();base=Path(__file__).resolve().parents[2]
    ap.add_argument('--source-root',type=Path,default=base/'sfc-live-contract-20261009')
    ap.add_argument('--sa1-root',type=Path,default=base/'sfc-sa1-kernel-20261009/upstream/bsnes/sfc/coprocessor/sa1')
    ap.add_argument('--out',type=Path,default=Path(__file__).with_name('address-mode-census.json'))
    args=ap.parse_args();r=args.source_root
    paths={name:r/f'private/6f-{name}-A1.json' for name in ('wide','oam')}
    docs={n:json.loads(p.read_text())['candidate_timing_experiment'] for n,p in paths.items()}
    lives={n:t['candidate_access_observation']['private_live_contract'] for n,t in docs.items()}
    a=lives['wide'];o=lives['oam'];steps=a['steps'];events=a['events']
    assert not a['overflow'] and not o['overflow'] and not a['hdma_enabled_observed']
    assert a['events']==o['events'] and a['dma']==o['dma'] and len(steps)==len(o['steps'])
    assert docs['wide']['final_serialized_machine_sha256']==docs['oam']['final_serialized_machine_sha256']
    for s,t in zip(steps,o['steps']):assert {k:v for k,v in s.items() if k not in ('owner','call_index')}=={k:v for k,v in t.items() if k not in ('owner','call_index')}
    complete={n:{rec['call_index']:rec for rec in t['records'] if rec['complete']} for n,t in docs.items()}
    jobs=sorted(set(complete['wide'])&set(complete['oam']));assert jobs==[1,2]
    labels={};exclusions=collections.Counter();selected_clocks=collections.Counter()
    for tag in ('wide','oam'):
        for rec in docs[tag]['records']:
            for i,s in enumerate(steps):
                if rec['arm_clock']<=s['clock']<(rec['end_clock'] or steps[-1]['end_clock']):
                    if rec['call_index'] not in jobs or not rec['complete']:exclusions['partial_candidate_window_steps']+=1;continue
                    own=lives[tag]['steps'][i]['owner']
                    if own==2:exclusions['interrupt_steps_in_complete_windows']+=1;continue
                    assert own==1 and s['opcode'] is not None and s['event']==0 and not s['dma_cycles']
                    assert i not in labels;labels[i]=(rec['call_index'],tag)
                    selected_clocks[(rec['call_index'],tag)]+=s['end_clock']-s['clock']
            if rec['complete']:assert selected_clocks[(rec['call_index'],tag)]==rec['candidate_cpu_master_cycles']
    bystep=collections.defaultdict(list)
    for e in events:bystep[e['step']].append(e)
    opspath=r/'yamabuki/src/core/cpu/ops.zig';source=opspath.read_text()
    modes={int(op,16):(fam,func.removesuffix('_').upper(),mode) for op,fam,func,mode in re.findall(r'0x([0-9A-Fa-f]{2}) => (readOp|storeOp|rmwOp)\(cpu, \.(\w+), [^\n]*?\.(\w+)\)',source)}
    rompath=r/'private/gradius3-jp.sfc';rom=rompath.read_bytes();assert len(rom)&(len(rom)-1)==0
    def fetch(s,n):
        bank=s['regs']['pbr'];pc=s['regs']['pc'];assert pc>=0x8000 and bank not in (0x7e,0x7f)
        return bytes(rom[((bank&127)*0x8000+((pc+j)&0x7fff))&(len(rom)-1)] for j in range(n))
    mode_stats=collections.defaultdict(Agg);part_stats=collections.defaultdict(Agg);flags=collections.defaultdict(Agg)
    site_stats={};operand_stats={};pointer_stats=collections.defaultdict(Agg);mmio_stats=collections.defaultdict(Agg)
    state_ops=collections.defaultdict(Agg);state_changes=collections.defaultdict(Agg);state_profile=collections.Counter()
    dp_counts=collections.Counter();stack_counts=collections.Counter();stack_unique=set();code_bytes=set();branch_stats=collections.Counter()
    long_banks=collections.defaultdict(Agg);pointer_origins=collections.defaultdict(Agg);producer_stats=collections.defaultdict(Agg)
    lastwriter={};verify=collections.Counter();footprint=set();all_data=set();out_flags=collections.Counter()
    bank_mechanisms=collections.defaultdict(Agg);dbr_transitions=collections.defaultdict(Agg);codebanks=collections.defaultdict(set)
    control_pointer_stats=collections.defaultdict(Agg);long_wram_classes=collections.defaultdict(Agg);dbr_values=collections.Counter()
    selective_sites={};selective_counts=collections.Counter();selective_agg=collections.defaultdict(Agg)
    selective_long_checks=collections.defaultdict(Agg);selective_jump_checks=collections.defaultdict(Agg)
    long_patches={};jump_patches={};bank_setters={};bank_setter_instances=[];decoded={}
    for i,s in enumerate(steps):
        ev=bystep[i]
        if i not in labels:
            for e in ev:
                w=wram_offset(e['addr'])
                if e['write'] and w is not None:lastwriter[w]=(i,pcid(s),s['opcode'])
            continue
        reg=s['regs'];op=s['opcode'];site=pcid(s);part=labels[i];data=[e for e in ev if e['kind']==0];stack=[e for e in ev if e['kind']==2]
        assert len(data)+len(stack)==len(ev)
        raw=fetch(s,4);assert raw[0]==op;verify['opcode_matches_private_ROM']+=1
        fam,name,mode=modes.get(op,('other',SPECIAL.get(op,'other'),'implied'))
        if op in BRANCHES:mode='branch';name='branch'
        if op in CONTROL:name,mode=CONTROL[op]
        if op in (0x20,0x4c):mode='control_abs'
        if op in (0x22,0x5c):mode='control_long'
        if op in (0x60,0x6b,0x40):mode='return'
        if op in (0xf4,0x62):mode='push_imm16'
        if op==0xd4:mode='push_dp_ind'
        if op in (0x54,0x44):mode='block_move'
        if op in (0xc2,0xe2,0x00,0x02,0x42):mode='imm8_special'
        width=1 if (reg['p'] & (0x10 if name in ('LDX','LDY','CPX','CPY','X','Y') else 0x20)) else 2
        size=1
        if mode in DIRECT|INDIRECT|{'sr','push_dp_ind','imm8_special'}:size=2
        elif mode in DB_MODES|{'abs_ind','abs_ind_x','abs_ind_long','control_abs','push_imm16','block_move'}:size=3
        elif mode in LONG_MODES|{'control_long'}:size=4
        elif mode=='imm':size=1+width
        elif mode=='branch':size=3 if op==0x82 else 2
        operand=int.from_bytes(raw[1:size],'little')
        decoded[i]={'mode':mode,'name':name,'family':fam,'size':size,'operand':operand}
        for j in range(size):
            ad=((reg['pbr']<<16)|reg['pc'])+j;code_bytes.add(ad);codebanks[reg['pbr']].add(ad)
        operand_key=(mode,operand) if mode in DIRECT|INDIRECT|DB_MODES|LONG_MODES|{'abs_ind','abs_ind_x','abs_ind_long','sr','push_dp_ind'} else None
        ix=reg['x']&(255 if reg['p']&0x10 else 65535);iy=reg['y']&(255 if reg['p']&0x10 else 65535)
        pointer=[];targets=data;new_addr=None;old_addr=None;ptr_size=0;local_flags=[]
        if mode in DIRECT:
            index=ix if mode=='dp_x' else iy if mode=='dp_y' else 0
            old_addr=dpaddr(reg,operand,index);new_addr=(0x6000+operand+index)&65535
        elif mode in {'abs','abs_x','abs_y'}:
            index=ix if mode=='abs_x' else iy if mode=='abs_y' else 0
            old_addr=((reg['dbr']<<16)+operand+index)&0xffffff;new_addr=(0x400000+operand+index)&0xffffff
        elif mode in LONG_MODES:
            index=ix if mode=='abs_long_x' else 0;old_addr=(operand+index)&0xffffff;new_addr=old_addr
            long_banks['explicit_WRAM_7e' if operand>>16==0x7e else 'explicit_WRAM_7f' if operand>>16==0x7f else 'other_bank'].add(site,targets)
            if any(domain(e['addr'])=='WRAM' for e in targets):
                cl='literal_bank_7e' if operand>>16==0x7e else 'literal_bank_7f' if operand>>16==0x7f else 'full_WRAM_target_via_indexed_bank_carry' if old_addr>>16 in (0x7e,0x7f) else 'system_bank_low_WRAM_mirror'
                long_wram_classes[cl].add(site,targets)
                options={delta for delta in (-0x3e0000,0x6000) if all(sa1_bw_offset((operand+delta+index+j)&0xffffff)==wram_offset(e['addr']) for j,e in enumerate(targets[:width]))}
                assert len(options)==1,(site,mode,'long rewrite unresolved')
                delta=next(iter(options));kind='full_WRAM_literal_delta_minus_3e0000' if delta<0 else 'low_mirror_literal_plus_6000'
                lp=long_patches.setdefault(site,{'delta':delta,'operand':operand,'width':3,'mode':mode,'DBRs':set(),'jobs':set()})
                assert lp['delta']==delta;lp['DBRs'].add(reg['dbr']);lp['jobs'].add(part[0])
                selective_long_checks[kind].add(site,targets)
        elif mode in INDIRECT|{'push_dp_ind'}:
            ptr_size=3 if mode in {'dp_ind_long','dp_ind_long_y'} else 2;pointer=data[:ptr_size];targets=data[ptr_size:]
            assert len(pointer)==ptr_size and all(not e['write'] for e in pointer)
            p=(reg['s']+operand)&65535 if mode=='sr_ind_y' else dpaddr(reg,operand,ix if mode=='dp_ind_x' else 0)
            assert [e['addr'] for e in pointer]==[(p+j)&65535 for j in range(ptr_size)]
            base=sum(e['value']<<(8*j) for j,e in enumerate(pointer))
            if mode!='push_dp_ind':
                old_addr=(base+(iy if mode.endswith('_y') else 0)+(0 if ptr_size==3 else reg['dbr']<<16))&0xffffff
                new_addr=(base+(iy if mode.endswith('_y') else 0)+(0 if ptr_size==3 else 0x400000))&0xffffff
            if ptr_size==3:
                banktag='explicit_WRAM_7e' if base>>16==0x7e else 'explicit_WRAM_7f' if base>>16==0x7f else 'other_bank'
                pointer_stats[banktag].add(site,targets)
                if base>>16 in (0x7e,0x7f):
                    local_flags.append('rewrite_24bit_WRAM_pointer_bank')
                    w=wram_offset(pointer[2]['addr']);producer=lastwriter.get(w)
                    origin='anchor_or_unobserved' if not producer else 'selected_partition_writer' if producer[0] in labels else 'outside_or_interrupt_writer'
                    pointer_origins[origin].add(site)
                    if producer:producer_stats[producer[1]].add(site)
            for e in pointer:
                dp_counts['indirect_pointer_read_bytes']+=1
                dp_counts['indirect_pointer_read_bytes_outside_original_low8KiB']+=e['addr']>=0x2000
                dp_counts['indirect_pointer_read_bytes_outside_translated_window']+=not (0x6000<=((e['addr']+0x6000)&65535)<0x8000)
        elif mode in {'abs_ind','abs_ind_x','abs_ind_long'}:
            ptr_size=3 if mode=='abs_ind_long' else 2;pointer=data;targets=[]
            p=(operand+(ix if mode=='abs_ind_x' else 0))&65535;bank=reg['pbr']<<16 if mode=='abs_ind_x' else 0
            assert len(pointer)==ptr_size and [e['addr'] for e in pointer]==[bank|((p+j)&65535) for j in range(ptr_size)]
            assert all(not e['write'] for e in pointer)
            control_pointer_stats[mode].add(site,pointer)
            if mode=='abs_ind' and all(wram_offset(e['addr']) is not None and e['addr']<0x2000 for e in pointer):
                assert all(sa1_bw_offset(((operand+0x6000+j)&65535))==wram_offset(e['addr']) for j,e in enumerate(pointer))
                selective_jump_checks['pointer_operand_plus_6000'].add(site,pointer)
                jp=jump_patches.setdefault(site,{'delta':0x6000,'operand':operand,'width':2,'mode':mode,'DBRs':set(),'jobs':set()})
                jp['DBRs'].add(reg['dbr']);jp['jobs'].add(part[0])
            if any(domain(e['addr'])=='WRAM' for e in pointer):local_flags.append('rewrite_bank0_control_pointer_storage')
            local_flags.append('control_pointer_targets_need_relocation_if_code_moves')
        elif mode=='sr':
            old_addr=(reg['s']+operand)&65535;local_flags.append('stack_relative_operand_requires_stack_rebase_validation')
        elif mode=='block_move':local_flags.append('rewrite_block_move_banks');raise AssertionError('Unimplemented observed block move')
        else:assert not data,(site,mode,'unclassified data event')
        if old_addr is not None:
            plusmask=65535 if mode in DIRECT|{'sr'} else 0xffffff
            expected=[old_addr,(old_addr+1)&plusmask][:width]
            if fam=='rmwOp':expected=expected+expected[::-1]
            assert [e['addr'] for e in targets]==expected,(site,mode,'EA reconstruction mismatch')
            assert [e['write'] for e in targets]==([False]*width+[True]*width if fam=='rmwOp' else [fam=='storeOp']*width)
            verify['data_instructions_EA_and_read_write_order_reconstructed']+=1
        if mode in DIRECT:
            dp_counts['direct_instructions']+=1;dp_counts[mode+'_instructions']+=1
            dp_counts['direct_data_byte_events']+=len(targets)
            dp_counts['direct_instructions_outside_original_low8KiB']+=any(e['addr']>=0x2000 for e in targets)
            dp_counts['direct_data_byte_events_outside_original_low8KiB']+=sum(e['addr']>=0x2000 for e in targets)
            if any(not (0x6000<=((e['addr']+0x6000)&65535)<0x8000) for e in targets):local_flags.append('direct_window_overflow')
            else:local_flags.append('D6000_direct_window_compatible')
        target_domains={domain(e['addr']) for e in targets}
        if 'SCPU_MMIO' in target_domains:local_flags.append('rewrite_SCPU_MMIO_service')
        if mode in DB_MODES and 'ROM' in target_domains:local_flags.append('rewrite_DBR_relative_ROM_reference')
        if mode in LONG_MODES and 'WRAM' in target_domains:local_flags.append('rewrite_long_WRAM_literal')
        if mode in DB_MODES and 'WRAM' in target_domains:
            assert new_addr is not None
            matches=all(sa1_bw_offset((new_addr+j)&0xffffff)==wram_offset(e['addr']) for j,e in enumerate(targets[:width]))
            local_flags.append('DBR40_WRAM_compatible' if matches else 'DBR40_WRAM_not_equivalent')
        if mode in {'abs','abs_x','abs_y'}:
            # Alternative: preserve ROM/system DBR, translate 7e/7f to 40/41,
            # then choose a single constant operand adjustment at each site.
            newdb={0x7e:0x40,0x7f:0x41}.get(reg['dbr'],reg['dbr'])
            index=ix if mode=='abs_x' else iy if mode=='abs_y' else 0
            options=set()
            for delta in (0,0x6000):
                cand=(newdb<<16)+((operand+delta)&65535)+index
                works=True
                for j,e in enumerate(targets[:width]):
                    expected_wram=wram_offset(e['addr']);ca=(cand+j)&0xffffff
                    if expected_wram is not None:works &= sa1_bw_offset(ca)==expected_wram
                    elif domain(e['addr'])=='ROM':works &= ca==e['addr']
                    else:works=False
                if works:options.add(delta)
            sel=selective_sites.setdefault(site,{'mode':mode,'possible_deltas':{0,0x6000},'aggregate':Agg(),'dbr_values':set(),'domains':set(),'WRAM_above_window':0,'system_WRAM_above_window':0})
            sel['possible_deltas'] &= options;sel['aggregate'].add(site,targets);sel['dbr_values'].add(f"${reg['dbr']:02x}");sel['domains'].update(target_domains)
            if 'WRAM' in target_domains:
                above=any(wram_offset(e['addr'])>=0x2000 for e in targets)
                sel['WRAM_above_window']+=above
                sel['system_WRAM_above_window']+=above and reg['dbr'] not in (0x7e,0x7f)
                selective_counts['WRAM_instructions']+=1
                selective_counts['WRAM_instructions_with_byte_above_low8KiB']+=above
                selective_counts['WRAM_instructions_system_DBR']+=reg['dbr'] not in (0x7e,0x7f)
                selective_counts['WRAM_instructions_full_WRAM_DBR']+=reg['dbr'] in (0x7e,0x7f)
                selective_counts['WRAM_instructions_system_DBR_with_byte_above_low8KiB']+=above and reg['dbr'] not in (0x7e,0x7f)
        if mode in LONG_MODES and target_domains=={'ROM'}:local_flags.append('long_ROM_reference_independent_of_DBR')
        if mode in {'dp_ind_long','dp_ind_long_y'} and target_domains=={'ROM'}:local_flags.append('long_ROM_pointer_independent_of_DBR')
        if mode in {'control_abs','control_long','branch','return'}:local_flags.append('control_flow_needs_fixups_only_if_code_moves')
        if op in SPECIAL:
            if op in (0x8b,0xab,0x4b,0x0b,0x2b,0x5b,0x7b,0x1b,0x3b,0x9a,0xba,0x54,0x44,0xfb,0xc2,0xe2,0x28):state_ops[SPECIAL[op]].add(site)
            if op==0xab:local_flags.append('DBR_restore_or_install_requires_new_ABI')
        nextreg=steps[i+1]['regs'] if i+1<len(steps) else a['final_regs']
        if op==0xab:
            assert len(stack)==1 and not stack[0]['write'] and stack[0]['value']==nextreg['dbr']
            producer=lastwriter.get(wram_offset(stack[0]['addr']))
            mechanism='unobserved_stack_source'
            if producer:
                pi,psite,pop=producer
                mechanism=SPECIAL.get(pop,'other')+' -> PLB'
                if pop==0x48 and pi>0 and steps[pi-1]['opcode']==0xa9:
                    before=steps[pi-1]
                    # Adjacent actual source instruction, not inferred from a coincidental byte pattern.
                    assert not before['regs']['p']&0x20 or stack[0]['value']==steps[pi]['regs']['a']&255
                    mechanism='LDA immediate -> PHA -> PLB'
                    if nextreg['dbr']==0x7e:
                        li=pi-1;ls=steps[li];lpc=pcid(ls)
                        assert ls['regs']['p']&0x20 and decoded[li]['operand']==0x7e
                        bp=bank_setters.setdefault(lpc,{'delta':-0x3e,'operand':0x7e,'width':1,'mode':'imm','DBRs':set(),'jobs':set(),'PHA_pc':psite,'PLB_pc':site})
                        bp['DBRs'].add(ls['regs']['dbr']);bp['jobs'].add(part[0]);bank_setter_instances.append((li,pi,i))
                mechanism += ' (producer '+psite+')'
            bank_mechanisms[mechanism].add(site)
            dbr_transitions[f"${reg['dbr']:02x}->${nextreg['dbr']:02x}"].add(site)
        for key in ('d','dbr','e','pbr'):
            if reg[key]!=nextreg[key]:state_changes[key+':'+name].add(site)
        for bit,label in ((0x20,'M_width'),(0x10,'X_width'),(0x08,'decimal')):
            if reg['p']&bit!=nextreg['p']&bit:state_changes[label+':'+name].add(site)
        state_profile['D_zero_steps' if reg['d']==0 else 'D_nonzero_steps']+=1
        state_profile['native_mode_steps' if not reg['e'] else 'emulation_mode_steps']+=1
        state_profile['M8_steps' if reg['p']&0x20 else 'M16_steps']+=1
        state_profile['X8_steps' if reg['p']&0x10 else 'X16_steps']+=1
        state_profile['decimal_set_steps' if reg['p']&0x08 else 'decimal_clear_steps']+=1
        state_profile['DBR_WRAM_7e_steps' if reg['dbr']==0x7e else 'DBR_WRAM_7f_steps' if reg['dbr']==0x7f else 'DBR_system_bank_steps' if reg['dbr']&127<64 else 'DBR_other_bank_steps']+=1
        dbr_values[f"${reg['dbr']:02x}"]+=1
        for e in stack:
            stack_counts['byte_events']+=1;stack_counts['write_bytes' if e['write'] else 'read_bytes']+=1;stack_unique.add(e['addr'])
            stack_counts['original_addresses_outside_SA1_low_IRAM']+=e['addr']>=0x800
        if stack:stack_counts['instructions']+=1
        for e in targets:
            if domain(e['addr'])=='SCPU_MMIO':mmio_stats[f"${e['addr']&65535:04x}"].add(site,[e])
        for e in data:
            all_data.add(e['addr']);w=wram_offset(e['addr'])
            if w is not None:footprint.add(w)
        mode_stats[mode].add(site,data,local_flags);part_stats[f'job{part[0]}:{part[1]}'].add(site,data,local_flags)
        for f in local_flags:flags[f].add(site,data)
        ss=site_stats.setdefault(site,{'mode':mode,'mnemonic':name,'aggregate':Agg(),'target_domains':set(),'pointer_domains':set(),'dbr_values':set(),'jobs':set(),'operand':operand,'width':size-1})
        assert ss['mode']==mode
        ss['aggregate'].add(site,data,local_flags);ss['target_domains'].update(target_domains);ss['pointer_domains'].update(domain(e['addr']) for e in pointer)
        ss['dbr_values'].add(f"${reg['dbr']:02x}");ss['jobs'].add(part[0])
        if operand_key is not None:
            os=operand_stats.setdefault(operand_key,{'aggregate':Agg(),'domains':set(),'sites':set(),'target_domains':set()})
            os['aggregate'].add(site,data);os['domains'].update(domain(e['addr']) for e in data);os['target_domains'].update(target_domains);os['sites'].add(site)
        verify['selected_instructions_accounted']+=1;verify['selected_byte_events_accounted']+=len(ev)
        for e in ev:
            w=wram_offset(e['addr'])
            if e['write'] and w is not None:lastwriter[w]=(i,site,op)
    mixed_sites=[{'pc':pc,'mode':v['mode'],'target_domains':sorted(v['target_domains']),'aggregate':v['aggregate'].view()} for pc,v in sorted(site_stats.items()) if len(v['target_domains'])>1]
    mixed_operands=[]
    for (mode,operand),v in sorted(operand_stats.items()):
        if len(v['target_domains'])<=1:continue
        mixed_operands.append({'group':f'mixed_literal_group_{len(mixed_operands)+1:03d}','mode':mode,'pc_sites':sorted(v['sites']),'target_domains':sorted(v['target_domains']),'aggregate':v['aggregate'].view()})
    for v in mode_stats.values():assert 'OTHER_UNCLASSIFIED' not in v.domains
    selective_view=[]
    absolute_patches={}
    for pc,v in sorted(selective_sites.items()):
        if v['possible_deltas']=={0}:treatment='unchanged_operand'
        elif v['possible_deltas']=={0x6000}:treatment='operand_plus_6000'
        elif v['possible_deltas']:treatment='either_tested_delta'
        elif v['domains']=={'SCPU_MMIO'}:treatment='SCPU_MMIO_service_required'
        else:treatment='cannot_use_single_tested_operand_delta'
        selective_agg[treatment].n+=v['aggregate'].n;selective_agg[treatment].sites.add(pc)
        selective_view.append({'pc':pc,'mode':v['mode'],'treatment':treatment,'observed_DBR_banks':sorted(v['dbr_values']),'domains':sorted(v['domains']),'WRAM_instructions_above_low8KiB':v['WRAM_above_window'],**v['aggregate'].view()})
        if treatment=='operand_plus_6000':
            sv=site_stats[pc];absolute_patches[pc]={'delta':0x6000,'operand':sv['operand'],'width':2,'mode':v['mode'],'DBRs':{int(b[1:],16) for b in v['dbr_values']},'jobs':sv['jobs']}
    # A is also modified when changing the 8-bit bank-load immediate. Follow
    # each original dynamic execution until A is overwritten or semantically
    # consumed. The intended PHA->PLB use is the only allowed tainted use.
    bank_a_results=[]
    for li,pi,bi in bank_setter_instances:
        outcome=None;path=[]
        for j in range(li+1,len(steps)):
            if j not in labels or labels[j]!=labels[li]:
                outcome={'status':'escaped_selected_partition_or_interrupt','at_pc':pcid(steps[j])};break
            si=steps[j];oi=si['opcode'];di=decoded[j];path.append(pcid(si))
            if j==pi:
                assert oi==0x48;continue
            writes_a=(di['family']=='readOp' and di['name']=='LDA') or oi in (0x68,0x8a,0x98,0x7b,0x3b)
            if writes_a:
                outcome={'status':'overwritten_before_other_A_use','at_pc':pcid(si),'overwrite_mnemonic':di['name'] if di['family']=='readOp' else {0x68:'PLA',0x8a:'TXA',0x98:'TYA',0x7b:'TDC',0x3b:'TSC'}[oi]};break
            reads_a=(di['family']=='readOp' and di['name'] not in ('LDA','LDX','LDY','CPX','CPY')) or (di['family']=='storeOp' and di['name']=='A') or (di['family']=='rmwOp' and di['name'] in ('TSB','TRB')) or oi in (0x0a,0x4a,0x2a,0x6a,0x1a,0x3a,0xaa,0xa8,0x5b,0x1b,0xeb,0x48,0x54,0x44)
            if reads_a:
                outcome={'status':'semantic_A_use_requires_treatment','at_pc':pcid(si),'consumer_mnemonic':di['name']};break
        assert outcome is not None
        bank_a_results.append({'job':labels[li][0],'partition':labels[li][1],'LDA_pc':pcid(steps[li]),'PHA_pc':pcid(steps[pi]),'PLB_pc':pcid(steps[bi]),'post_load_instructions_through_outcome':len(path),'path_pc_ids':path,**outcome})
    def rom_offset(addr):return (((addr>>16)&127)*0x8000+(addr&0x7fff))&(len(rom)-1)
    patch_list=[]
    for group,registry in [('absolute_low_WRAM',absolute_patches),('long_WRAM',long_patches),('bank0_JMP_pointer',jump_patches),('DBR_bank_load',bank_setters)]:
        for pc,p in sorted(registry.items()):
            addr=int(pc,16);width=p['width'];new=(p['operand']+p['delta'])&((1<<(width*8))-1)
            oldbytes=p['operand'].to_bytes(width,'little');newbytes=new.to_bytes(width,'little')
            change_cpu=[addr+1+j for j in range(width) if oldbytes[j]!=newbytes[j]]
            row={'pc':pc,'mode':p['mode'],'treatment':group,'operand_cpu_start':f'{addr+1:06x}','operand_ROM_file_offset':rom_offset(addr+1),'operand_width_bytes':width,'operand_delta':p['delta'],'arithmetic_modulus_bits':width*8,'changed_CPU_byte_locations':[f'{q:06x}' for q in change_cpu],'changed_ROM_file_offsets':[rom_offset(q) for q in change_cpu],'observed_DBR_banks':[f'${b:02x}' for b in sorted(p['DBRs'])],'observed_jobs':sorted(p['jobs'])}
            if group=='DBR_bank_load':row.update({'PHA_pc':p['PHA_pc'],'PLB_pc':p['PLB_pc'],'A_liveness_proved_for_all_observed_executions':all(x['status']=='overwritten_before_other_A_use' for x in bank_a_results if x['LDA_pc']==pc)})
            patch_list.append(row)
    changed_offsets={off for p in patch_list for off in p['changed_ROM_file_offsets']}
    code_offsets={rom_offset(addr) for addr in code_bytes}
    math_offsets={rom_offset(int(pc,16)+j) for pc in flags['rewrite_SCPU_MMIO_service'].sites for j in range(3)}
    overlap={'selected_patch_reads':collections.Counter(),'all_trace_patch_reads':collections.Counter(),'selected_math_site_reads':collections.Counter(),'selected_code_reads':collections.Counter()}
    overlap_readers=collections.defaultdict(set)
    for e in events:
        if e['write'] or e['kind']!=0 or domain(e['addr'])!='ROM':continue
        off=rom_offset(e['addr']);selected=e['step'] in labels;reader=pcid(steps[e['step']])
        if off in changed_offsets:
            overlap['all_trace_patch_reads'][off]+=1;overlap_readers['all_trace_patch_readers'].add(reader)
            if selected:overlap['selected_patch_reads'][off]+=1;overlap_readers['selected_patch_readers'].add(reader)
        if selected and off in math_offsets:overlap['selected_math_site_reads'][off]+=1;overlap_readers['selected_math_site_readers'].add(reader)
        if selected and off in code_offsets:overlap['selected_code_reads'][off]+=1
    overlap_view={key:{'byte_read_events':sum(c.values()),'unique_ROM_file_offsets':len(c),'ROM_file_offsets':sorted(c)} for key,c in overlap.items()}
    overlap_view['readers']={k:sorted(v) for k,v in overlap_readers.items()}
    srckeys={'observer':r/'yamabuki/src/core/live_contract.zig','ops':opspath,'CPU':r/'yamabuki/src/core/cpu/wdc65816.zig','SCPU_mapper':r/'yamabuki/src/core/memory/mappers.zig','SA1_memory':args.sa1_root/'memory.cpp','SA1_BWRAM':args.sa1_root/'bwram.cpp'}
    result={
      'schema_version':1,
      'scope':'Two complete combined jobs; wide and OAM are paired by matching call_index. Interrupt instructions and the partial third wide call are excluded. This is a finite observed census, not a universal reachability proof or a port.',
      'proposal':{'D':'$6000','DBR':'$40','CBM':'0 linear mode','state':'BW-RAM offset matches canonical original WRAM offset','stack_and_selected_code':'I-RAM; relocation not executed in this audit'},
      'privacy':{'ROM_bytes_emitted':False,'raw_trace_registers_emitted':False,'raw_memory_values_emitted':False,'instruction_operands_emitted':False,'static_instruction_addresses_are_identifiers':True},
      'sources':{'trace_sha256':{k:sha(v) for k,v in paths.items()},'private_ROM_sha256':sha(rompath),'code_sha256':{k:sha(v) for k,v in srckeys.items()}},
      'validation':{**dict(verify),'trace_runs_same_except_owner_labels':True,'same_final_machine_hash':True,'observer_overflow':False,'HDMA_seen':False,'all_selected_modes_classified':True,'observed_effective_addresses_reconstructed_against_core_semantics':True},
      'selected':{'jobs':jobs,'instructions':len(labels),'static_instruction_sites':len(site_stats),'unique_observed_instruction_byte_addresses':len(code_bytes),'data_byte_events':sum(v.reads+v.writes for v in mode_stats.values()),'stack_byte_events':stack_counts['byte_events'],'unique_canonical_WRAM_data_bytes':len(footprint),'canonical_WRAM_data_bank_byte_counts':dict(collections.Counter('$7e' if p<65536 else '$7f' for p in footprint)),'highest_observed_canonical_WRAM_offset':f'${max(footprint):05x}','partitions':{k:v.view() for k,v in sorted(part_stats.items())},'excluded':dict(exclusions)},
      'observed_code_banks':{f'${bank:02x}':{'observed_instruction_bytes':len(vals),'first_observed_byte':f'{min(vals):06x}','last_observed_byte':f'{max(vals):06x}','contiguous_observed_byte_ranges':ranges(vals)} for bank,vals in sorted(codebanks.items())},
      'mode_census':{k:v.view() for k,v in sorted(mode_stats.items())},
      'direct_window':dict(dp_counts),
      'stack':{**dict(stack_counts),'unique_original_byte_addresses':len(stack_unique),'original_stack_addresses_also_used_as_data':len(stack_unique&footprint),'caveat':'Stack is bank zero and is not moved by D or DBR. A private I-RAM stack and correct initial return frame are required; its aliases to state must be checked after relocation.'},
      'state_profile':dict(state_profile),
      'observed_DBR_bank_step_counts':dict(sorted(dbr_values.items())),
      'selective_operand_alternative':{'mapping':'Preserve original system/ROM DBR; translate DBR7e/7f to 40/41. For each absolute/absolute-indexed site, test unchanged operand versus operand+6000 modulo 65536 against every observed target byte. Preserve original ROM target identity.','counts':dict(selective_counts),'treatments':{k:v.view() for k,v in sorted(selective_agg.items())},'long_WRAM_equivalence_checks':{k:v.view() for k,v in sorted(selective_long_checks.items())},'indirect_control_pointer_equivalence_checks':{k:v.view() for k,v in sorted(selective_jump_checks.items())},'sites':selective_view,'caveat':'Observed address equivalence only. PLB/stack-source rewriting, low-WRAM explicit long aliases, JMP pointer relocation, math service replacement, and interface validation remain required.'},
      'PLB_transitions_including_unchanged':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(dbr_transitions.items())},
      'PLB_stack_provenance':{k:{**v.view(),'PLB_pc_sites':sorted(v.sites)} for k,v in sorted(bank_mechanisms.items())},
      'bank_load_A_liveness':{'mechanism':'Change only 8-bit immediate 7e to 40. Both set N=0/Z=0, preserve all other flags, and leave the accumulator high byte unchanged. Track every observed execution through the intentional PHA/PLB until overwrite or another A consumer.','executions':len(bank_a_results),'all_observed_overwritten_before_other_A_use':all(x['status']=='overwritten_before_other_A_use' for x in bank_a_results),'instances':bank_a_results},
      'generator_site_metadata':{'policy':'selective_operand_alternative','scope':'Only observed jobs 1 and 2. No ROM bytes are supplied. Apply against the exact private ROM hash and validate new execution; this is a proposed patch plan, not a verified port.','sites':patch_list,'unique_ROM_bytes_that_would_change':len(changed_offsets),'math_service_sites_requiring_separate_implementation':sorted(flags['rewrite_SCPU_MMIO_service'].sites)},
      'data_reads_overlapping_proposed_code_changes':overlap_view,
      'state_instructions':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(state_ops.items())},
      'state_changes':{k:v.view() for k,v in sorted(state_changes.items())},
      'classification_census':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(flags.items())},
      'static_mixing':{'definition':'Target-domain mixing at one static PC versus the same encoded mode-and-operand literal shared by multiple PCs. Pointer-fetch storage is counted separately from dereferenced target. No operands are emitted.','mixed_static_pc_sites':mixed_sites,'mixed_mode_operand_groups':mixed_operands},
      'long_literal_banks':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(long_banks.items())},
      'long_WRAM_rewrite_classes':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(long_wram_classes.items())},
      'long_indirect_pointer_banks':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(pointer_stats.items())},
      'explicit_WRAM_pointer_bank_provenance':{k:v.view() for k,v in sorted(pointer_origins.items())},
      'explicit_WRAM_pointer_bank_producer_sites':[{'pc':pc,**v.view()} for pc,v in sorted(producer_stats.items())],
      'SCPU_MMIO':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(mmio_stats.items())},
      'control_indirect_pointer_storage':{k:{**v.view(),'pc_sites':sorted(v.sites)} for k,v in sorted(control_pointer_stats.items())},
      'minimal_remaining_integration_barriers':[
        {'barrier':'Choose the DBR policy and rewrite only affected references.','fixed_DBR40':'24 observed ROM-reference sites need treatment; 8 PLB sites must honor the translated ABI.','selective_original_DBR':'51 observed absolute/indexed low-WRAM sites take +6000; 27 full-WRAM sites keep operands while the 3 immediate-load mechanisms that install DBR7e must install DBR40. ROM references and DBR01 restores keep their original meaning.'},
        {'barrier':'Translate fixed bank references and bank-zero control-pointer storage.','observed_work':'13 long sites take a 24-bit literal delta of -3e0000, including 3 whose indexing carries into full WRAM from a different literal bank. Three long low-WRAM-mirror sites take +6000. All 13 JMP (abs) pointer-storage operands take +6000. These transformations match every observed target byte. If code moves, pointed-to code addresses also need relocation.'},
        {'barrier':'Replace S-CPU multiply service.','observed_work':'20 multiply invocations across both jobs use 16-bit STA at 02815f and LDA at 028166, totaling 80 accesses to 4202/4203/4216/4217. The SA-1 does not directly expose these S-CPU math registers; use a validated SA-1/software shim preserving outputs and relevant flags.'},
        {'barrier':'Initialize and validate a private stack and chosen code placement.','observed_work':'22 unique original stack bytes, 3990 stack byte events, and no data/stack-address aliases are observed. The original stack lies outside low I-RAM and is unaffected by D. The observed code union is 3685 bytes, larger than 2 KiB I-RAM, so keep most code in correctly mapped ROM or use selective placement and fixups.'},
        {'barrier':'Run bounded translated functional fixtures before any performance claim.','observed_work':'Reproduce each complete combined job with correct imports, resident state, original code/ROM-table bank identities, reconstructed entry/return frames, and checked exported state. Address equivalence alone does not validate arithmetic replacement, register/flag ABI, or host synchronization.'}
      ],
      'static_sites':[{'pc':pc,'mode':v['mode'],'mnemonic':v['mnemonic'],'observed_DBR_banks':sorted(v['dbr_values']),'observed_jobs':sorted(v['jobs']),'target_domains':sorted(v['target_domains']),'pointer_domains':sorted(v['pointer_domains']),**v['aggregate'].view()} for pc,v in sorted(site_stats.items())],
      'limitations':['No whole-partition SA-1 timing estimate is made. Original trace clocks are used only to validate exact ownership boundaries.','Address equivalence is conditional on initializing CBM linear mode, sufficient BW-RAM capacity, access/write enable, correct ROM mapping, and rewriting DBR setters before execution.','Unseen paths, self-modification after porting, asynchronous sharing, interrupt/DMA ownership, translated pointer production, and relocated control-flow targets require integration validation.','A passing address calculation is not proof that CPU state/flags/call ABI or external side effects are preserved.']}
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ('selected','direct_window','state_profile','state_changes','static_mixing','long_literal_banks','long_indirect_pointer_banks','explicit_WRAM_pointer_bank_provenance','explicit_WRAM_pointer_bank_producer_sites','SCPU_MMIO')},indent=2))

if __name__=='__main__':main()
