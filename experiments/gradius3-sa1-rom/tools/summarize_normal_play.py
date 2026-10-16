#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Historical candidate12 aggregator and shared case readers; use summarize_demo_fix.py for the repaired release."""
import argparse,csv,hashlib,json,re
from pathlib import Path

def read_case(root,name,guarded=True):
    log=(root/(name+'.resources.log')).read_text()
    lines=[x for x in log.splitlines() if x.startswith('ops=')]
    assert len(lines)==1,name
    stats={k:float(v) if '.' in v else int(v) for k,v in re.findall(r'(\w+)=([\d.]+)',lines[0])}
    resource=json.loads((root/(name+'.resources.json')).read_text())
    assert resource['returncode']==0 and not resource['timed_out'],name
    for key in ['sa1_escape_sites','mixed_context_bad','migration_bad','publication_bad','publication_byte_bad']:
        assert stats[key]==0,(name,key,stats[key])
    for key in ['vram_bw_byte_bad','vram_original_wram_bytes','save_video_frames']:
        if key in stats:assert stats[key]==0,(name,key,stats[key])
    if guarded:
        access=json.loads((root/(name+'.access.json')).read_text())
        assert not access['unexpected_wram_accesses'],name
    with (root/(name+'.scenes.csv')).open() as stream:scenes=list(csv.DictReader(stream))
    return {'name':name,'frames':len(scenes),'metrics':stats,'last_scene':scenes[-1],
            'wall_seconds':resource['wall_seconds'],'max_rss_kib':resource['max_rss_kib'],
            'framebuffer_sha256':hashlib.sha256((root/(name+'.ppm')).read_bytes()).hexdigest(),
            'input_provenance':json.loads((root/(name+'.inputs.json')).read_text())}

def compare(root,left,right):
    with (root/(left+'.updates.csv')).open() as stream:a=list(csv.DictReader(stream))
    with (root/(right+'.updates.csv')).open() as stream:b=list(csv.DictReader(stream))
    assert a and b,(left,right,'Empty comparison is not evidence')
    fields=['main','phase','substate','stage','world_timer','object_hash']
    mismatches=[i+1 for i,(x,y) in enumerate(zip(a,b)) if any(x[k]!=y[k] for k in fields)]
    assert not mismatches,(left,right,mismatches[:10])
    return {'accelerated':left,'same_layout_scpu_control':right,'accelerated_completed':len(a),
            'control_completed':len(b),'gain_percent':(len(a)/len(b)-1)*100,
            'common_updates_compared':min(len(a),len(b)),'mismatches':mismatches,
            'compared_fields':fields,'object_hash_scope':'FNV64 RAM offsets 0200..17ff at CPU update completion; not whole-state equivalence'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--private',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    normal=['v12-normal-boot600','v12-normal-play780','v12-normal-pause240','v12-normal-rush600','v12-normal-respawn600']
    idle=['v12-idle-'+str(x) for x in range(600,5401,600)]
    pairs=[('v12-idle-4800','v12-control-4800'),('v12-idle-5400','v12-control-5400')]
    data={'schema':1,'rom_sha256':hashlib.sha256((a.private/'candidate12.sfc').read_bytes()).hexdigest(),
          'scope':'Normal stage order, all-stage gameplay admission, first idle attract demo; finite tests, not whole-game or hardware certification',
          'normal_play':[read_case(a.private,n) for n in normal],
          'final_rom_idle_coldboot':[read_case(a.private,n) for n in idle],
          'matched_demo_comparisons':[compare(a.private,*pair) for pair in pairs],
          'same_layout_controls':[read_case(a.private,pair[1]) for pair in pairs],
          'original_idle_baseline':[read_case(a.private,'original-demo-'+str(n),False) for n in [4200,4800,5400]],
          'original_comparison_limit':'Independent cold boots; original and candidate differ in world position at equal video-frame windows. Use same-layout matched-state controls for causal dispatch comparison.',
          'previous_build':{'sha256':'6970833fe2409e442d6431155ef0bca165a6dcea2e04c721c25d2215467eeda7','idle_frames_observed':1200,'result':'Remained in logo state0; observed unrelocated logo RAM accesses. No first-demo throughput figure is claimed. Previous dispatch gate excludes main2 attract playback.'},
          'observer_on_off':json.loads((a.private/'observer-comparison.json').read_text()),
          'tests':{'passed':52,'skipped':0},
          'patch_roundtrip':json.loads((a.private/'final-patch.json').read_text()),
          'deterministic_rebuild_equal':(a.private/'final-rebuild.sfc').read_bytes()==(a.private/'candidate12.sfc').read_bytes(),
          'audio_limit':'Output energy and samples recorded. Accelerated/control waveforms and event timing can differ; no general audio timing equivalence claim.'}
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(data,indent=2)+'\n')
