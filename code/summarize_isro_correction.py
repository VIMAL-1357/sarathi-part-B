"""Summarize ISRO continuation controls and all completed normal/load cases."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
TLS='cluster_4703745979_6884057005'
def read(p):return json.loads(Path(p).read_text())
def main():
    diagnostic=Path((ROOT/'experiments/results/isro_correction/latest.txt').read_text());folder=Path((diagnostic/'validation_directory.txt').read_text());plan=read(folder/'plan.json')
    rows=[];fields=['collisions','completed','fully_drained','teleports','completed_delay_s','peak_queue_pcu']
    progress={r['id']:r for r in read(folder/'progress.json')}
    for j in plan['jobs']:
        case=Path(j['spec_file']).parent;a=read(case/'result.json');r=read(Path(j['reference_spec']).parent/'result.json');c,b=a['cycles'][0],r['cycles'][0]
        events=read(case/'geometry_events.json')['events'] if (case/'geometry_events.json').exists() else []
        target={(e['collider'],e['victim'],e['lane']) for e in events if e['lane'].startswith(':'+TLS+'_')}
        prior=read(Path(j['single_path_reference']).parent/'result.json')['cycles'][0] if j.get('single_path_reference') else None
        rows.append(dict(id=j['id'],seed=j['seed'],load=j['load'],treatment=j['isro_treatment'],return_code=progress[j['id']]['return_code'],software_passed=a['software_passed'],metrics={k:dict(candidate=c[k],production_reference=b[k],single_path_reference=prior[k] if prior else None) for k in fields},isro_collision_records=len(target) if j['isro_treatment']!='control' else None,control_matches=all(c[k]==b[k] for k in fields) if j['isro_treatment']=='control' else None))
    integrity=read(folder/'execution.json');diagnostic_changes=[p for p,h in read(diagnostic/'plan.json')['sha256'].items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]
    candidates={}
    for kind in ['isro','single_isro']:
        subset=[r for r in rows if r['treatment']==kind];failures=[]
        for row in subset:
            m=row['metrics']
            if row['return_code'] or not row['software_passed']:failures.append(row['id']+': worker failure')
            if row['isro_collision_records']:failures.append(row['id']+': ISRO collision remains')
            if m['collisions']['candidate']>m['collisions']['production_reference']:failures.append(row['id']+': corridor collision increase')
            if m['completed']['candidate']<m['completed']['production_reference']:failures.append(row['id']+': fewer completed trips')
            if m['teleports']['candidate']>m['teleports']['production_reference']:failures.append(row['id']+': more teleports')
            if row['load']==1 and not m['fully_drained']['candidate']:failures.append(row['id']+': normal demand did not drain')
        if integrity['changed_inputs'] or diagnostic_changes:failures.append('Input integrity changed')
        if not all(r['control_matches'] and r['software_passed'] and r['return_code']==0 for r in rows if r['treatment']=='control'):failures.append('Unchanged worker control mismatch')
        candidates[kind]=dict(qualifies_for_further_promotion_checks=not failures,failures=failures)
    output=dict(diagnostic_directory=str(diagnostic),campaign_directory=str(folder),production_changed=False,controls=read(diagnostic/'controls.json'),integrity=integrity,diagnostic_input_changes=diagnostic_changes,rows=rows,candidates=candidates)
    (ROOT/'experiments/results/isro_correction_report.json').write_text(json.dumps(output,indent=2))
    lines=['# ISRO collision correction','','## Reproduced cause','','On the earlier single-turn-path candidate, seed 4107 reproduces the ISRO collision at 686–687 seconds. Both vehicles are bikes, h8_172 (turning, link 8) and h8_193 (straight, link 7), starting side by side in lane 1259587206_1. They overlap immediately after the signal changes to GGGrrrGGg. This is a same-approach diverging-movement conflict, not an oncoming-traffic collision or a missing all-red transition.','','Two in-process continuations from 674 and 682 seconds matched the initial state and full recorded trajectory and reproduced both collision ticks. The diagnostic worker now binds an explicitly validated experimental manifest before importing scenario configuration; default diagnostics retain their original selection.','','## Correction tested','','Link 8 receives an isolated protected green, separating it from all straight movements. Existing yellow, all-red, rear-clearance checks and maximum-green enforcement remain active. The original static cycle length is retained. No driver parameters, filtering, collision checking, class mix or routes are changed. Two variants were tested: ISRO protection on the production Wind-only plan, and the same protection on the previous single-path candidate. These remain experimental pending the results below.','','## Identical-cohort regression and load results','','| Seed | Load | Variant | Corridor collisions production → candidate | Completed production → candidate | Candidate drained | ISRO collision records |','|---:|---:|---|---:|---:|---|---:|']
    for row in rows:
        m=row['metrics'];c=m['collisions'];f=m['completed'];lines.append(f"| {row['seed']} | {row['load']}× | {row['treatment']} | {c['production_reference']} → {c['candidate']} | {f['production_reference']} → {f['candidate']} | {m['fully_drained']['candidate']} | {row['isro_collision_records'] if row['isro_collision_records'] is not None else 'control'} |")
    lines+=['','## Promotion checks','']
    for name,candidate in candidates.items():
        lines.append(name+': '+('eligible for further ambulance and default-integration checks' if candidate['qualifies_for_further_promotion_checks'] else 'rejected for default activation'))
        lines.extend('- '+failure for failure in candidate['failures']);lines.append('')
    lines+=['All failed physical outcomes are retained. Heavy-load cases stop at 900 seconds, so completed-trip delay is censored while vehicles remain. Collision counts are cohort measurements, not real-road safety probabilities. Passing software checks does not imply collision-free traffic. This campaign uses already-inspected traffic seeds; it is regression testing, not pristine held-out validation.']
    (ROOT/'ISRO_CORRECTION_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print(json.dumps(candidates,indent=2))
if __name__=='__main__':main()
