#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Fail-closed release aggregation for a fresh-ROM full unattended rotation."""
import argparse,csv,hashlib,json,re
from pathlib import Path
from summarize_normal_play import read_case,compare
from summarize_demo_fix import normal_milestones
from check_demo_rotation import read_chain,analyze,expected_streams
from check_game_progress import check
from run_release_tests import source_hashes
from build_normal_scpu_control import build as control_build

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def provenance(root,name):return json.loads((root/(name+'.inputs.json')).read_text())
CORE_KEYS=['coldboot-resident-probe','coldboot-sa1.bml','ipl.rom']
def core_files(files):
    assert all(k in files for k in CORE_KEYS),'Missing core provenance'
    return {k:files[k] for k in CORE_KEYS}
def verify_update_log(root,case,carry_pending=0):
    with (root/(case['name']+'.updates.csv')).open() as f:rows=list(csv.DictReader(f))
    count=case['metrics']['completed'];frames=case['frames']
    assert len(rows)==count,(case['name'],'Truncated completed-update log')
    with (root/(case['name']+'.scenes.csv')).open() as f:scenes=list(csv.DictReader(f))
    assert [int(r['completed']) for r in rows]==list(range(1,count+1)),case['name']
    assert [int(r['frame']) for r in scenes]==list(range(frames)),case['name']
    positions=[int(r['frame']) for r in rows]
    assert positions==sorted(positions) and all(0<=n<frames for n in positions),case['name']
    index=0;last_accepted=0
    for frame,r in enumerate(scenes):
        while index<len(rows) and positions[index]<=frame:index+=1
        accepted=int(r['accepted']);completed=int(r['completed'])
        assert completed==index and accepted>=last_accepted,case['name']
        assert carry_pending+accepted-completed in [0,1],(case['name'],frame,'Invalid pending balance')
        last_accepted=accepted
    for k in ['accepted','completed','audio_samples']:
        assert int(case['last_scene'][k])==case['metrics'][k],(case['name'],'Scene/resource counter mismatch',k)
    metrics=case['metrics']
    assert all(k in metrics for k in ['save_video_frames','save_updates','save_accepted','save_audio_samples','save_sa1_cycles']),case['name']
    assert metrics['save_video_frames']==0,case['name']
    before=scenes[-2] if len(scenes)>1 else {}
    for delta,total in [('save_updates','completed'),('save_accepted','accepted'),('save_audio_samples','audio_samples')]:
        assert 0<=metrics[delta]<=metrics[total]-int(before.get(total,0)),(case['name'],delta)
    assert metrics['save_sa1_cycles']>=0,case['name']
    return rows

def verify_chain(root,names,rom,idle=False):
    previous=None;cases=[];fixed=None;pending=0
    for name in names:
        case=read_case(root,name);verify_update_log(root,case,pending);p=case['input_provenance'];files=p['files']
        core=core_files(files)
        if fixed is None:fixed=core
        assert core==fixed,name
        assert all(k in case['metrics'] for k in ['vram_bw_bytes','vram_bw_byte_bad','vram_original_wram_bytes']),name
        assert files.get(rom.name)==digest(rom),name
        assert p['frames']==case['frames'],name
        assert not p['observer_off'],name
        states={k:v for k,v in files.items() if k.endswith('.state')}
        assert states==({previous.name:digest(previous)} if previous else {}),name
        if idle:
            assert case['frames']==600,name
            assert files.get('idle.input')==hashlib.sha256(b'').hexdigest(),name
            stable={k:v for k,v in files.items() if not k.endswith('.state')}
            if previous is not None:
                assert stable=={k:v for k,v in cases[-1]['input_provenance']['files'].items() if not k.endswith('.state')},name
        with (root/(name+'.scenes.csv')).open() as f:progress=check(list(csv.DictReader(f)))
        assert not progress['stalls'],name
        pending+=case['metrics']['accepted']-case['metrics']['completed']
        assert pending in [0,1],(name,'Invalid cumulative update balance',pending)
        case['pending_updates_at_snapshot']=pending
        case['progress']=progress;cases.append(case);previous=root/(name+'.state')
    assert cases and pending==0 and int(cases[-1]['last_scene']['busy'])==0,'Final release snapshot must be quiescent'
    return cases

def delayed_milestones(root,tag):
    def rows(label):
        with (root/(tag+'-delayed-'+label+'.scenes.csv')).open() as f:return list(csv.DictReader(f))
    menu=rows('menu780');play=rows('play1080')
    assert any(r['state']=='1' for r in menu),'Delayed Start must reach title/menu'
    active=[r for r in play if (r['state'],r['substate'],r['stage'])==('4','6','0')]
    assert len(active)>=120 and int(active[-1]['world_timer'])>int(active[0]['world_timer'])
    return {'delayed_start_reaches_menu':True,'normal_stage':0,'active_gameplay_frames':len(active),'last_world_timer':int(active[-1]['world_timer'])}

def summarize(root,rom,tag,frames,config):
    assert frames>0 and frames%600==0
    idle=[f'{tag}-idle-{n}' for n in range(600,frames+1,600)]
    normal=[f'{tag}-normal-{n}' for n in ['boot600','play780','pause240','rush600','respawn600']]
    delayed=[f'{tag}-delayed-{n}' for n in ['boot600','menu780','play1080']]
    cases=verify_chain(root,idle,rom,True)+verify_chain(root,normal,rom)+verify_chain(root,delayed,rom)
    case_by_name={c['name']:c for c in cases}
    expected_core={k:digest(root/k) if k!='coldboot-sa1.bml' else digest(root.parent/'source'/k) for k in CORE_KEYS}
    assert expected_core['coldboot-resident-probe']==config['probe_sha256']
    assert all(core_files(c['input_provenance']['files'])==expected_core for c in cases)
    normal_inputs=[('coldboot-inputs-boot600.txt',600),('coldboot-inputs-stage2-select780.txt',780),('normal-pause240.txt',240),('coldboot-inputs-rush600.txt',600),('normal-idle.txt',600)]
    delayed_inputs=[('normal-idle.txt',600),('coldboot-inputs-stage2-select780.txt',780),('normal-delayed-start1080.txt',1080)]
    for name,(input_name,duration) in zip(normal+delayed,normal_inputs+delayed_inputs):
        c=case_by_name[name];assert c['frames']==duration
        assert c['input_provenance']['files'].get(input_name)==digest(root.parent/'inputs'/input_name),name

    layout=json.loads((Path(__file__).resolve().parent.parent/'source/demo-rotation-layout.json').read_text())
    rotation=analyze(*read_chain([root/n for n in idle]),layout,expected=expected_streams(rom.read_bytes(),layout))
    assert rotation['complete'],rotation['errors']
    control=root/(tag+'-control.sfc')
    assert control.read_bytes()==control_build(rom.read_bytes())
    controls=[];comparisons=[];active_coverage={e['selector']:0 for e in layout['entries']};exit_verified=set()
    def read_csv(name,suffix):
        with (root/(name+suffix)).open() as f:return list(csv.DictReader(f))
    for pair in config['controls']:
        lefts=pair['accelerated'] if isinstance(pair['accelerated'],list) else [pair['accelerated']]
        rights=pair['control'] if isinstance(pair['control'],list) else [pair['control']]
        assert len(lefts)==len(rights) and lefts
        control_pending=0
        indices=[idle.index(n) for n in lefts]
        assert indices==list(range(indices[0],indices[0]+len(indices))),pair
        assert indices[0]>0 and case_by_name[idle[indices[0]-1]]['pending_updates_at_snapshot']==0 and int(case_by_name[idle[indices[0]-1]]['last_scene']['busy'])==0,('Control seed must be quiescent',pair)
        for i,(left,right) in enumerate(zip(lefts,rights)):
            a=provenance(root,left);b=provenance(root,right)
            assert b['files'].get(control.name)==digest(control),right
            assert a['frames']==b['frames']==600 and not b['observer_off'],right
            omit=lambda files:{k:v for k,v in files.items() if not k.endswith(('.sfc','.state'))}
            assert omit(a['files'])==omit(b['files']),pair
            states={k:v for k,v in b['files'].items() if k.endswith('.state')}
            if i==0:
                assert states=={k:v for k,v in a['files'].items() if k.endswith('.state')},pair
            else:
                previous=root/(rights[i-1]+'.state')
                assert states=={previous.name:digest(previous)},pair
            c=read_case(root,right);verify_update_log(root,c,control_pending);assert c['frames']==600
            assert not check(read_csv(right,'.scenes.csv'))['stalls'],right
            control_pending+=c['metrics']['accepted']-c['metrics']['completed']
            assert control_pending in [0,1],right
            c['pending_updates_at_snapshot']=control_pending
            controls.append(c)
        a=[r for n in lefts for r in read_csv(n,'.updates.csv')]
        b=[r for n in rights for r in read_csv(n,'.updates.csv')]
        fields=['main','phase','substate','stage','world_timer','object_hash']
        count=min(len(a),len(b))
        if pair.get('verify_exit'):
            # Compare the complete pre-death path through the exit update,
            # not later ranking/video scheduling where equal-frame timing differs.
            exit_indices=[]
            for rows in [a,b]:
                exit_indices.append(next((i for i,r in enumerate(rows) if r['main']=='2' and r['phase']=='2'),None))
            assert exit_indices[0] is not None and exit_indices[0]==exit_indices[1],pair
            count=exit_indices[0]+1
        assert count>0
        assert all(all(x[k]==y[k] for k in fields) for x,y in zip(a[:count],b[:count])),pair
        def consumed_prefix(names):
            offset=0;events=[]
            for name in names:
                for event in read_csv(name,'.demo-consumes.csv'):
                    ordinal=offset+int(event['completed_before'])
                    if ordinal<count:events.append((ordinal,int(event['selector']),int(event['cursor']),int(event['remaining'])))
                offset+=len(read_csv(name,'.updates.csv'))
            return events
        source_consumes=consumed_prefix(lefts);control_consumes=consumed_prefix(rights)
        assert source_consumes==control_consumes,(pair,'Script consumption differs over compared update prefix')
        stage=next(e['stage'] for e in layout['entries'] if e['selector']==pair['selector'])
        active=sum(r['main']=='2' and r['phase']=='1' and r['substate']=='6' and int(r['stage'])==stage for r in a[:count])
        active_coverage[pair['selector']]+=active
        comparison={'accelerated':lefts,'same_layout_scpu_control':rights,'common_updates_compared':count,
          'active_updates_compared':active,'script_consumes_compared':len(source_consumes),'selector':pair['selector'],'stage':stage,'mismatches':[],
          'accelerated_completed':len(a),'control_completed':len(b),'gain_percent':(len(a)/len(b)-1)*100,
          'compared_fields':fields,'object_hash_scope':'FNV64 RAM0200..17ff; not whole-machine equivalence'}
        if pair.get('verify_exit'):
            comparison['whole_window_update_count_difference_percent']=comparison.pop('gain_percent')
            states=[k for k in provenance(root,lefts[0])['files'] if k.endswith('.state')]
            assert len(states)==1
            seed=read_csv(states[0][:-6],'.scenes.csv')[-1]
            assert (seed['state'],seed['main_substate'],seed['substate'],int(seed['stage']))==('2','1','6',stage),pair
            observed=[seed['substate']]+[r['substate'] for r in a[:count]]
            progress=0
            for sub in observed:
                if progress<3 and sub==['6','7','8'][progress]:progress+=1
            assert progress==3,('Missing pre-death trajectory',pair)
            x=[e for n in lefts for e in read_csv(n,'.demo-exits.csv')]
            y=[e for n in rights for e in read_csv(n,'.demo-exits.csv')]
            assert len(x)==len(y)==1,pair
            keys=['selector','stage','substate','cursor','remaining','world_timer','reason']
            assert all(x[0][k]==y[0][k] for k in keys),pair
            assert int(x[0]['selector'])==pair['selector']
            exit_verified.add(pair['selector']);comparison['matching_exit']={k:x[0][k] for k in keys}
        else:assert active>=300,pair
        comparisons.append(comparison)
    assert all(n>=300 for n in active_coverage.values()),active_coverage
    lifecycle={int(s['exit']['selector']) for s in rotation['selections'][:4] if s['exit']['reason']=='death_or_lifecycle'}
    assert lifecycle<=exit_verified,('Unverified lifecycle exits',lifecycle-exit_verified)
    observer=[];active_observer=False
    assert len(config['observer_on'])==len(set(config['observer_on'])),'Duplicate observer cases'
    for on_name in config['observer_on']:
        assert on_name in idle+normal
        with (root/(on_name+'.scenes.csv')).open() as f:observer_scenes=list(csv.DictReader(f))
        active_observer|=sum(r['state'] in ['2','4'] and (r['state']=='4' or r['main_substate']=='1') and r['substate']=='6' and r['pause']=='0' for r in observer_scenes)>=120
        off_name=on_name+'-off';a=read_case(root,on_name);b=read_case(root,off_name,False)
        assert b['input_provenance']['observer_off']
        assert a['input_provenance']['files']==b['input_provenance']['files']
        assert a['frames']==b['frames']==a['input_provenance']['frames']==b['input_provenance']['frames']
        item={'on':on_name,'off':off_name,'hashes':{},'audio':{}}
        for suffix in ['.state','.bwram','.iram','.ppm']:
            x=root/(on_name+suffix);y=root/(off_name+suffix);assert x.read_bytes()==y.read_bytes(),(on_name,suffix)
            item['hashes'][suffix]=digest(x)
        for k in ['audio_samples','audio_hash_fnv64','audio_energy']:
            assert a['metrics'][k]==b['metrics'][k],(on_name,k);item['audio'][k]=a['metrics'][k]
        observer.append(item)
    assert tag+'-normal-boot600' in config['observer_on'] and len(observer)>=2 and active_observer
    patch=json.loads((root/(tag+'-patch.json')).read_text())
    assert patch['roundtrip_equal'] and patch['target_sha256']==digest(rom)
    assert rom.read_bytes()==(root/(tag+'-rebuild.sfc')).read_bytes()
    test_log=(root/(tag+'-tests-final.log')).read_text()
    count=re.search(r'Ran (\d+) tests',test_log)
    assert count and int(count[1])>=91 and test_log.rstrip().endswith('OK') and 'skipped=' not in test_log
    test_record=json.loads((root/(tag+'-tests-final.json')).read_text())
    assert test_record['command']=='python3 -m unittest discover -s tools -p test_*.py'
    assert test_record['returncode']==0 and test_record['skipped']==0 and test_record['passed']==int(count[1])
    assert test_record['source_rom_sha256']==layout['source_sha256']
    assert test_record['target_rom_sha256']==digest(rom) and test_record['source_hashes']==source_hashes()
    assert test_record['log_sha256']==hashlib.sha256(test_log.encode()).hexdigest()
    return {'schema':1,'rom_sha256':digest(rom),'scope':'Normal stage order; complete unattended four-selection demo rotation and advancing wrap; finite controller regression. No whole-game or hardware certification.',
      'negative_reproduction':json.loads((Path(__file__).resolve().parent.parent/'results/demo-rotation-negative.json').read_text()),
      'final_rom_cases':cases,'demo_rotation':rotation,'normal_play':normal_milestones(root,tag),'delayed_start':delayed_milestones(root,tag),
      'controls':controls,'equal_update_comparisons':comparisons,'active_control_coverage':active_coverage,'lifecycle_exit_selectors_verified':sorted(exit_verified),
      'observer_noninterference':observer,'patch_roundtrip':patch,'deterministic_rebuild_equal':True,
      'tests':test_record,
      'limits':['No all-stage, all-weapon, two-player or hardware certification.','Equal-prefix object checks are not whole-machine equivalence.','Audio event timing can differ after acceleration.','Raw ROM, patch, save, image and audit data are excluded from the repository.']}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ['private','rom','config','output']:p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--tag',required=True);p.add_argument('--frames',type=int,required=True);a=p.parse_args()
    result=summarize(a.private,a.rom,a.tag,a.frames,json.loads(a.config.read_text()))
    a.output.write_text(json.dumps(result,indent=2)+'\n')
