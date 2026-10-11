#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Export aggregate evidence and normalized resources, never ROM/RAM/state bytes."""
import hashlib,json,shutil
from pathlib import Path
R=Path(__file__).resolve().parents[1];OUT=R/'publish/results/2026-10-11/gradius3-sa1-rom';OUT.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
write=lambda p,j:p.write_text(json.dumps(j,indent=2)+'\n')
names=['boot-oam-v02-600','boot-original-input600','menu-final-original-600','menu-final-sa1-600','bubble-setup-stage-select-sa1','bubble-power-sa1']+[f'bubble-traverse-sa1-{i}' for i in range(1,7)]+['bubble-held-sa1-600','bubble-held-scpu-600','bubble-compare-sa1-600','bubble-compare-scpu-600','post-death-sa1-300','observer-bubble-on1','observer-bubble-off','observer-bubble-on2']
runs={};resources=[]
for n in names:
 p=R/'resources'/f'{n}.log';j=json.loads(next(l for l in p.read_text().splitlines() if l.startswith('{')));j['private_log_sha256']=sha(p);times=j.pop('oam_times');ordered=sorted(times);j['oam_distribution']={'samples':len(times),'min':min(times) if times else None,'median':ordered[len(times)//2] if times else None,'p90':ordered[min(len(times)-1,len(times)*9//10)] if times else None,'max':max(times) if times else None,'interval_list_sha256':hashlib.sha256(json.dumps(times,separators=(',',':')).encode()).hexdigest()};runs[n]=j
for n in names+['unit-tests-final','compile-dma-context-8','link-dma-context-8']+[p.stem for p in (R/'resources').glob('oracle-*.json')]:
 p=R/'resources'/f'{n}.json';j=json.loads(p.read_text());j['record_id']=n;j['original_record_sha256']=sha(p)
 j['argv']=[x.replace(str(R.parent.resolve()),'${WORKSPACE}').replace('sfc-sa1-rom-20261011','${ROM_WORK}').replace('sfc-live-contract-20261009/private/gradius3-jp.sfc','${OWNER_SOURCE_ROM}') for x in j['argv']]
 assert j['returncode']==0 and not j['timed_out'];resources.append(j)
write(OUT/'runtime-aggregates.json',runs);write(OUT/'bounded-resources.json',resources)
for p in (R/'evidence').glob('*.json'):shutil.copyfile(p,OUT/p.name)
shutil.copyfile(R/'resources/unit-tests-final.log',OUT/'unit-tests.log')
a=R/'private/boot-oam-v02-600.ppm';b=R/'private/boot-original-input600.ppm';assert a.read_bytes()==b.read_bytes()
write(OUT/'boot-visual-check.json',{'input_frames':600,'original_ppm_sha256':sha(b),'converted_ppm_sha256':sha(a),'all_pixels_equal':True,'full_audio_equivalence_claimed':False})
base=(R/'private/gradius3-sa1-baseline-v02.sfc').read_bytes();converted=(R/'private/gradius3-sa1-oam-v02.sfc').read_bytes();diff=[i for i,(a,b) in enumerate(zip(base,converted)) if a!=b];assert diff==[0x2a3,0x2a4,0x2a5,0x7fdc,0x7fdd,0x7fde,0x7fdf]
anchor=R/'private/bubble-traverse-sa1-6.state'
write(OUT/'same-state-design.json',{'baseline_sha256':hashlib.sha256(base).hexdigest(),'converted_sha256':hashlib.sha256(converted).hexdigest(),'changed_rom_offsets':diff,'same_sa1_cartridge_otherwise':True,'private_anchor_sha256':sha(anchor),'original_lorom_state_used':False,'baseline_first_partial_job_note':'anchor serializes an in-progress candidate interface; both variants finish that inherited job before the first wholly observed call','sa1_baseline_instruction_count_note':'1148 inherited SA1 instructions occur before the first full baseline OAM call; later calls stay on SCPU'})
a=runs['bubble-held-scpu-600'];b=runs['bubble-held-sa1-600']
assert a['busy_flag1_rejections']==301 and b['busy_flag1_rejections']==250 and a['updates']==299 and b['updates']==350
for j in [a,b,runs['menu-final-original-600'],runs['menu-final-sa1-600']]:
 assert j['hdma_active_instructions_during_oam']==j['dma0_restore_byte_failures']==j['S_D_DBR_E_restore_field_failures']==0
assert json.loads((OUT/'observer-noninterference.json').read_text())['pass']
neg=json.loads((OUT/'oracle-bubble-negative.json').read_text());assert not neg['pass'] and not neg['all_output_bytes_equal']
write(OUT/'manifest.json',{'scope':'live complete OAM routine offload; broad game logic remains SCPU','source_rom_immutable_sha256':'47ddf3204dc99421f6029eaaed4eaa1a6660b5ddf2f07a5c2cd5879c70ca9043','output_rom_sha256':hashlib.sha256(converted).hexdigest(),'bubble_video_frames':600,'bubble_setup_pokes':'346=2,350=2 after each frame, benchmark only','busy_rejection_reduction_percent':100*(a['busy_rejects']-b['busy_rejects'])/a['busy_rejects'],'accepted_update_increase_percent':100*(b['updates']-a['updates'])/a['updates'],'static_cfg_sites':314,'live_same_input_oracles_passed':5,'unit_tests_passed':11,'altered_output_negative_control_rejected':True,'observer_on_off_on_equal':True,'original_lorom_boot_and_menu_checked':True,'same_state_bubble_uses_sa1_layout_scpu_baseline':True,'hardware_tested':False,'second_emulator_tested':False,'all_scenes_tested':False,'header_autodetection_frontend_tested':False,'input_scene_recipe':'../../../experiments/gradius3-sa1-rom/scene-recipe.json','docs':'../../../docs/GRADIUS3_SA1_ROM_2026-10-11.md'})
print('Exported aggregate evidence:',OUT)
