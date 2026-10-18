#!/usr/bin/env python3
"""Assemble a shareable finite-test report from already-completed evidence only."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from check_stage_transition import check, digest


def summarize(result):
    return {k: result[k] for k in ['status','rom_sha256','boss_initialized','boss_hp_steps',
            'boss_defeated','stage0_to1','stage1_advancing_updates','required_stage1_advancing_updates',
            'max_stage1_stall_frames','first_freeze','guard_failures','violations']}


def assemble(candidate_prefixes, baseline_prefixes, candidate_hash, baseline_hash, minimum=600):
    candidate = check(candidate_prefixes, candidate_hash, minimum)
    baseline = check(baseline_prefixes, baseline_hash, minimum)
    report = {'schema':1, 'candidate':summarize(candidate), 'baseline':summarize(baseline),
              'coverage':[{'segment':s['prefix'],'frames':s['frames'],'observer':s['observer'],
                           'effective_address_coverage':s['effective_address_coverage'],
                           'player_death_inhibition':s['assisted_player_death_inhibition']} for s in candidate['segments']],
              'scope':'Finite stage1 boss defeat, transition, and at least600 advancing stage2 updates; not whole-game or real-hardware certification.',
              'assistance':'During designated traversal segments the frontend sets only player death-inhibition wordD4/D5 to0001 while main4/substate6 is active. Original routine00:D808 reads D4 and returns without setting death state when nonzero. No boss HP, stage, or CE-clear fields are modified. The ROM itself is not altered by assistance.',
              'control':'The old build completes the same observed16-to0 boss-hit sequence and then freezes under the same D4 assistance. Thus the assistance does not hide the reported transition defect in the control run.',
              'provenance':'Input, executable and ROM hashes plus saved-state ancestry are checked. Fast-guarded segments retain lifecycle/publication/migration/mixed/escape checks but do not claim effective-address audit coverage. Full-audit segments are labeled separately.',
              'ready_for_review':candidate['status']=='passed' and baseline['first_freeze'] is not None}
    # Preserve safe internal resolution while emitting only shareable basenames/hashes.
    def pre_defeat_prefix(prefixes, result):
        event = result.get('boss_defeated')
        if event:
            for i, prefix in enumerate(prefixes):
                if Path(prefix).name == event['prefix'] and i:
                    return Path(prefixes[i-1])
        return None
    ca, ba = pre_defeat_prefix(candidate_prefixes, candidate), pre_defeat_prefix(baseline_prefixes, baseline)
    if ca is not None and ba is not None:
        report['pre_defeat_boundary'] = {}
        for ext in ['.state', '.bwram']:
            cp, bp = Path(str(ca)+ext), Path(str(ba)+ext)
            if cp.is_file() and bp.is_file():
                report['pre_defeat_boundary'][ext[1:]] = {'candidate_file':cp.name,'baseline_file':bp.name,
                    'candidate_sha256':digest(cp),'baseline_sha256':digest(bp),
                    'bytes':cp.stat().st_size,'exact_equal':cp.read_bytes()==bp.read_bytes()}
    report['full_transition_access_checks'] = []
    at_boss = False
    for prefix, segment in zip(candidate_prefixes, candidate['segments']):
        if candidate.get('boss_defeated') and segment['prefix']==candidate['boss_defeated']['prefix']:
            at_boss = True
        if at_boss and segment['effective_address_coverage']:
            audit = Path(str(prefix)+'.audit.tsv')
            command = [sys.executable, str(Path(__file__).with_name('check_coldboot_accesses.py')), str(audit)]
            proc = subprocess.run(command, capture_output=True, text=True)
            access = json.loads(proc.stdout)
            access['passed'] = proc.returncode == 0
            access['audit_sha256'] = digest(audit)
            report['full_transition_access_checks'].append(access)
    report['ready_for_review'] = report['ready_for_review'] and bool(report['full_transition_access_checks']) and all(a['passed'] for a in report['full_transition_access_checks'])
    lines=['# Gradius III SA-1 stage-transition test','',
           f"Candidate result: {candidate['status']}. Baseline result: {baseline['status']}.",
           f"Candidate stage2 advancing updates: {candidate['stage1_advancing_updates']} / required {minimum}.",
           f"Baseline stage2 advancing updates: {baseline['stage1_advancing_updates']}; longest active-world stall: {baseline['max_stage1_stall_frames']} frames.",'',
           'Full transition access checks: '+', '.join(str(a.get('contexts',0))+' contexts, '+str(len(a.get('unexpected_wram_accesses',[])))+' unexpected accesses' for a in report['full_transition_access_checks'])+'.','',
           'Pre-defeat candidate and baseline saved-state/BW-RAM equality: '+str({k:v['exact_equal'] for k,v in report.get('pre_defeat_boundary',{}).items()})+'.','',
           '## Assistance and control','',report['assistance'],'',report['control'],'',
           '## Coverage and limits','',report['provenance'],'',report['scope'],'',
           'Candidate ROM SHA256: '+candidate_hash,
           'Baseline ROM SHA256: '+baseline_hash,'',
           'This report is a local review artifact. It does not publish or deliver a build.','']
    return report, '\n'.join(lines)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate-prefixes',nargs='+',type=Path,required=True)
    p.add_argument('--baseline-prefixes',nargs='+',type=Path,required=True)
    p.add_argument('--candidate-sha256',required=True)
    p.add_argument('--baseline-sha256',required=True)
    p.add_argument('--min-stage1-updates',type=int,default=600)
    p.add_argument('--baseline-ancestry-review',type=Path,help='Optional bounded historical ancestry supplement; does not replace strict checks')
    p.add_argument('--output',type=Path,required=True,help='Output stem for.json and.md')
    a=p.parse_args()
    report,markdown=assemble(a.candidate_prefixes,a.baseline_prefixes,a.candidate_sha256,a.baseline_sha256,a.min_stage1_updates)
    if a.baseline_ancestry_review:
        historical=json.loads(a.baseline_ancestry_review.read_text())
        if historical.get('rom_sha256') != a.baseline_sha256:
            raise ValueError('Baseline ancestry supplement ROM mismatch')
        report['baseline_full_ancestry']={k:historical[k] for k in ['status','starts_at_cold_boot','limitations','interpretation']}
        report['baseline_full_ancestry']['segment_count']=len(historical['segments'])
        report['baseline_full_ancestry']['segment_prefixes']=[s['prefix'] for s in historical['segments']]
        markdown+='\n## Baseline cold-boot ancestry\n\n'+historical['interpretation']+'\n\nHistorical limits:\n'+'\n'.join('- '+x for x in historical['limitations'])+'\n'
    a.output.parent.mkdir(parents=True,exist_ok=True)
    Path(str(a.output)+'.json').write_text(json.dumps(report,indent=2)+'\n')
    Path(str(a.output)+'.md').write_text(markdown)
    print(json.dumps({'ready_for_review':report['ready_for_review'],'candidate_status':report['candidate']['status'],'stage1_advancing_updates':report['candidate']['stage1_advancing_updates']}))
    return 0 if report['ready_for_review'] else 1


if __name__=='__main__':raise SystemExit(main())
