#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Verify and aggregate the final fixed ROM's full first-demo regression."""
import argparse,csv,hashlib,json
from pathlib import Path
from summarize_normal_play import read_case,compare
from check_attract_cycle import analyze
from check_game_progress import check
from build_normal_scpu_control import build as control_build

def normal_milestones(root,tag):
    def rows(name):
        with (root/(tag+'-normal-'+name+'.scenes.csv')).open() as stream:return list(csv.DictReader(stream))
    play=rows('play780');pause=rows('pause240');rush=rows('rush600');respawn=rows('respawn600')
    entered=[x for x in play if (x['state'],x['substate'],x['stage'])==('4','6','0')]
    assert entered and int(play[-1]['world_timer'])>0
    paused=[x for x in pause if x['pause']=='1']
    assert len(paused)==120 and len({x['world_timer'] for x in paused})==1
    assert pause[-1]['pause']=='0' and int(pause[-1]['world_timer'])>int(paused[-1]['world_timer'])
    ordered=[];phase=0
    for i,x in enumerate(rush+respawn):
        if x['state']=='4' and x['stage']=='0' and int(x['substate'])==[7,8,6][phase]:
            ordered.append({'substate':int(x['substate']),'frame_from_rush_start':i});phase+=1
            if phase==3:break
    assert phase==3 and respawn[-1]['substate']=='6' and int(respawn[-1]['world_timer'])>0
    return {'normal_stage':0,'first_gameplay_frame_in_play_case':int(entered[0]['frame']),'paused_frames':len(paused),'pause_resumed':True,'death_and_respawn_events':ordered,'respawn_gameplay_timer':int(respawn[-1]['world_timer'])}

def summarize(root,tag,frames,rom):
    assert frames>0 and frames%600==0
    idle=[f'{tag}-idle-{n}' for n in range(600,frames+1,600)]
    normal=[f'{tag}-normal-{n}' for n in ['boot600','play780','pause240','rush600','respawn600']]
    cases=[read_case(root,n) for n in idle+normal]
    sha=hashlib.sha256(rom.read_bytes()).hexdigest()
    for c in cases:
        assert c['input_provenance']['files'].get(rom.name)==sha,c['name']
        with (root/(c['name']+'.scenes.csv')).open() as stream:progress=check(list(csv.DictReader(stream)))
        assert c['frames']==c['input_provenance']['frames'],c['name']
        assert int(c['last_scene']['busy'])==0 and c['metrics']['accepted']==c['metrics']['completed'],c['name']
        assert not progress['stalls'],c['name']
        c['progress']=progress
    # Every continuation must descend from the preceding final-ROM state.
    for chain in [idle,normal]:
        previous=None
        for name in chain:
            provenance=json.loads((root/(name+'.inputs.json')).read_text())
            states={k:v for k,v in provenance['files'].items() if k.endswith('.state')}
            if previous is None:assert not states,name
            else:
                state=root/(previous+'.state')
                assert states=={state.name:hashlib.sha256(state.read_bytes()).hexdigest()},name
            if chain is idle:assert provenance['frames']==600,name
            previous=name
    cycle=analyze([root/(n+'.scenes.csv') for n in idle])
    assert cycle['first_demo_exit_to_attract_restart'] and not cycle['progress']['stalls']
    pairs=[(f'{tag}-idle-{n}',f'{tag}-control-{n}') for n in [6600,7200]]
    control=root/(tag+'-control.sfc')
    assert control.read_bytes()==control_build(rom.read_bytes())
    control_sha=hashlib.sha256(control.read_bytes()).hexdigest()
    controls=[read_case(root,b) for a,b in pairs]
    for case in controls:
        assert case['input_provenance']['files'].get(control.name)==control_sha,case['name']
        assert case['frames']==case['input_provenance']['frames']==600,case['name']
        with (root/(case['name']+'.scenes.csv')).open() as stream:assert not check(list(csv.DictReader(stream)))['stalls'],case['name']
        assert int(case['last_scene']['busy'])==0 and case['metrics']['accepted']==case['metrics']['completed'],case['name']
    comparisons=[compare(root,*p) for p in pairs]
    for comparison in comparisons:assert comparison['common_updates_compared']>=300,comparison
    for left,right in pairs:
        a=json.loads((root/(left+'.inputs.json')).read_text())['files']
        b=json.loads((root/(right+'.inputs.json')).read_text())['files']
        assert {k:v for k,v in a.items() if not k.endswith('.sfc')}=={k:v for k,v in b.items() if not k.endswith('.sfc')},(left,right)
    observer={'cases':[],'all_equal':True}
    for on_name in [tag+'-normal-boot600',tag+'-idle-6600']:
        off_name=on_name+'-off'
        on=read_case(root,on_name);off=read_case(root,off_name,False)
        assert not on['input_provenance']['observer_off'] and off['input_provenance']['observer_off']
        assert off['input_provenance']['files']==on['input_provenance']['files']
        assert off['input_provenance']['files'].get(rom.name)==sha
        case={'on':on_name,'off':off_name,'file_hashes':{},'audio':{}}
        for suffix in ['.state','.bwram','.iram','.ppm']:
            a=(root/(on_name+suffix)).read_bytes();b=(root/(off_name+suffix)).read_bytes()
            assert a==b,(on_name,suffix)
            case['file_hashes'][suffix]=hashlib.sha256(a).hexdigest()
        for key in ['audio_samples','audio_hash_fnv64','audio_energy']:
            assert on['metrics'][key]==off['metrics'][key],(on_name,key)
            case['audio'][key]=on['metrics'][key]
        observer['cases'].append(case)
    (root/(tag+'-observer.json')).write_text(json.dumps(observer,indent=2)+'\n')
    patch=json.loads((root/(tag+'-patch.json')).read_text())
    assert patch['roundtrip_equal'] and patch['target_sha256']==sha
    assert rom.read_bytes()==(root/(tag+'-rebuild.sfc')).read_bytes()
    negative=json.loads((root/'delivered-freeze-evidence.json').read_text())
    early_prefix={}
    for n in range(600,5401,600):
        earlier=json.loads((root/(f'v12-idle-{n}.inputs.json')).read_text())
        assert earlier['files']['candidate12.sfc']==negative['delivered_rom_sha256']
        early_prefix[n]={}
        for suffix in ['.state','.bwram','.iram','.ppm','.updates.csv']:
            a=(root/(f'{tag}-idle-{n}'+suffix)).read_bytes();b=(root/(f'v12-idle-{n}'+suffix)).read_bytes()
            assert a==b,(n,suffix)
            early_prefix[n][suffix]=True
    test_log=(root/'freeze-tests-final.log').read_text()
    assert 'Ran 74 tests' in test_log and test_log.rstrip().endswith('OK')

    return {'schema':1,'rom_sha256':sha,'scope':'Normal stage order; first unattended demo through exit, cleanup, ranking and attract restart; finite normal gameplay regression, not whole-game or hardware certification.',
      'delivered_failure':negative,'final_rom_coldboot_and_normal_cases':cases,'first_attract_cycle':cycle,
      'normal_play_milestones':normal_milestones(root,tag),'same_layout_control_cases':controls,'equal_completed_update_comparisons':comparisons,
      'observer_on_off':observer,'patch_roundtrip':patch,'unchanged_early_prefix':early_prefix,
      'tests':{'passed':74,'skipped':0,'log_sha256':hashlib.sha256(test_log.encode()).hexdigest()},
      'deterministic_rebuild_equal':rom.read_bytes()==(root/(tag+'-rebuild.sfc')).read_bytes(),
      'limits':['No all-stage, all-weapon, two-player or hardware certification.','Object-state equal-prefix checks are not whole-state equivalence.','Audio outputs are monitored, not asserted waveform/time identical after acceleration.','Raw ROM, BPS, saves, traces and images excluded from repository.']}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['private','rom','output']:p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--tag',required=True);p.add_argument('--frames',type=int,required=True);a=p.parse_args()
    result=summarize(a.private,a.tag,a.frames,a.rom)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n')
