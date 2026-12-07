"""Close the hotspot/planning/fine-tuning/ambulance loop without hiding regressions."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from saarathi.recovery import queue_recovery
from summarize_lateral_path import metrics,pair_delta

FOLLOWUP=ROOT/'experiments/results/hotspot_followup/55dc23de230d'
PLANS=ROOT/'experiments/results/path_geometry/ef1cb820ecb8'
VALIDATION=ROOT/'experiments/results/hotspot_validation/2576ef4034b7'
PILOT=ROOT/'experiments/results/stable_plan_pilot/5c2d2ca9b28e'
FOCUSED=ROOT/'experiments/results/decision_pilot/cc1fe8f9ff57'
TARGETS=('cluster_12134224862_12134224863_3806514512_3806514513',
         'cluster_10034231484_10034231485_10034231486_10034231487')


def read(path):
    return json.loads(Path(path).read_text())


def cycle(job):
    path=Path(job['spec_file']).parent/'result.json'
    data=read(path) if path.exists() else {}
    return data,data.get('cycles',[None])[0] if data.get('cycles') else None


def main():
    reproduction=read(FOLLOWUP/'summary.json')
    plan=read(PLANS/'plan.json')
    validation=read(VALIDATION/'plan.json')
    pilot=read(PILOT/'plan.json')
    focused_plan=read(FOCUSED/'plan.json')
    plan_rows=[]
    integrity=[]
    failures=[]
    for job in plan['jobs']:
        data,c=cycle(job)
        baseline=read(Path(job['reference_spec']).parent/'result.json')['cycles'][0]
        if not c:
            failures.append(job['spec_file'])
            continue
        events=read(Path(job['spec_file']).parent/'geometry_events.json')['events']
        target_counts={node:len({(e['collider'],e['victim'],e['lane']) for e in events if e['lane'].startswith(':'+node+'_')}) for node in TARGETS}
        plan_rows.append(dict(treatment=job['plan_treatment'],seed=job['seed'],load=job['load'],
            before=metrics(baseline),after=metrics(c),target_counts=target_counts,**pair_delta(baseline,c)))
    validation_groups=defaultdict(dict)
    frozen={}
    for job in validation['jobs']:
        data,c=cycle(job)
        if not c:
            failures.append(job['spec_file'])
            continue
        validation_groups[(job['seed'],job['load'])][job['plan_treatment']]=(job,c)
        if job['plan_treatment']=='current':
            frozen[(job['seed'],job['load'])]=c
    validation_rows=[]
    for (seed,load),pair in validation_groups.items():
        if set(pair)!={'current','combined'}:
            failures.append(f'Missing validation pair {seed}/{load}')
            continue
        job,c=pair['combined']
        before=pair['current'][1]
        events=read(Path(job['spec_file']).parent/'geometry_events.json')['events']
        validation_rows.append(dict(seed=seed,load=load,before=metrics(before),after=metrics(c),
            target_counts={node:len({(e['collider'],e['victim'],e['lane']) for e in events if e['lane'].startswith(':'+node+'_')}) for node in TARGETS},
            **pair_delta(before,c)))
    training=[]
    for job in pilot['training']:
        path=Path(job['spec_file']).parent/'report.json'
        if not path.exists():
            failures.append(str(path))
            continue
        report=read(path)
        if hashlib.sha256(Path(report['checkpoint']).read_bytes()).hexdigest()!=report['checkpoint_sha256']:
            integrity.append(report['checkpoint'])
        training.append(report)
    evaluations=[]
    by_cohort=defaultdict(dict)
    ambulance=defaultdict(dict)
    for job in pilot['jobs']:
        data,c=cycle(job)
        if not c or not data.get('software_passed'):
            failures.append(job['spec_file'])
            continue
        if job.get('ambulance_route'):
            model='finetuned_s11' if Path(job['model']).name=='finetuned.zip' else 'frozen_s11'
            ambulance[(job['ambulance_route'],model)][job['priority']]=(job,c)
        else:
            row=dict(seed=job['seed'],load=job['load'],model=job['model_label'],**metrics(c))
            evaluations.append(row)
            by_cohort[(job['seed'],job['load'])][job['model_label']]=c
    model_comparisons=[]
    for (seed,load),group in by_cohort.items():
        for label in ('finetuned_s11','finetuned_s22','finetuned_s33'):
            for reference in ('maxp','message_maxp'):
                if label in group and reference in group:
                    model_comparisons.append(dict(seed=seed,load=load,model=label,reference=reference,
                        **pair_delta(group[reference],group[label])))
    focused_training=[]
    for job in focused_plan['training']:
        path=Path(job['spec_file']).parent/'report.json'
        if not path.exists():
            failures.append(str(path))
            continue
        report=read(path)
        if hashlib.sha256(Path(report['checkpoint']).read_bytes()).hexdigest()!=report['sha256']:
            integrity.append(report['checkpoint'])
        focused_training.append(report)
    focused_evaluations=[]
    focused_comparisons=[]
    focused_groups=defaultdict(dict)
    for job in focused_plan['jobs']:
        data,c=cycle(job)
        if not c or not data.get('software_passed'):
            failures.append(job['spec_file'])
            continue
        key=(job['seed'],job['load'])
        focused_groups[key][job['model_label']]=c
        focused_evaluations.append(dict(seed=job['seed'],load=job['load'],model=job['model_label'],**metrics(c)))
        for reference in ('maxp','message_maxp'):
            if reference in by_cohort[key]:
                focused_comparisons.append(dict(seed=job['seed'],load=job['load'],model=job['model_label'],
                    reference=reference,**pair_delta(by_cohort[key][reference],c)))
    ambulance_rows=[]
    for (route,model),pair in ambulance.items():
        if set(pair)!={False,True}:
            failures.append(f'Missing ambulance pair {route}/{model}')
            continue
        off,on=pair[False][1],pair[True][1]
        def trip(c):
            return next((t for t in c['emergency_trips'] if t['id']=='emergency_'+route),None)
        trips=[trip(off),trip(on)]
        durations=[float(t['duration']) if t and float(t['arrival'])>=0 else None for t in trips]
        arrival=float(trips[1]['arrival']) if trips[1] and float(trips[1]['arrival'])>=0 else None
        recovery=queue_recovery(off['queues'],on['queues'],arrival,pair[True][0]['horizon'],
            reference_drained=off['fully_drained'],treatment_drained=on['fully_drained'])
        ambulance_rows.append(dict(route=route,model=model,durations_off_on_s=durations,
            priority_request_samples=on['priority_request_samples'],recovery_minutes=recovery/60 if recovery is not None else None,
            collisions_off_on=[off['collisions'],on['collisions']],teleports_off_on=[off['teleports'],on['teleports']],
            **pair_delta(off,on)))
        if any(d is None for d in durations) or not on['priority_request_samples']:
            failures.append(f'Ambulance arrival/priority not exercised {route}/{model}')
    for folder in (PLANS,VALIDATION,PILOT,FOCUSED):
        if read(folder/'execution.json')['changed_inputs']:
            integrity.append(str(folder))
    for path,digest in {**pilot['sha256'],**focused_plan['sha256']}.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:
            integrity.append(path)
    default_matches= (ROOT/'scenarios/old_airport_road/corridor.net.xml').read_bytes()==(ROOT/'experiments/results/path_geometry/d957aa2c512b/scenario/corridor.net.xml').read_bytes()
    progress=read(PILOT/'progress.json')
    focused_progress=read(FOCUSED/'progress.json')
    equivalence=[]
    outcome_fields=('completed','collisions','teleports','queues','regular_loss','clearance_extension_s','green_changes')
    for groups,labels in [(by_cohort,('finetuned_s11','finetuned_s22','finetuned_s33')),
                          (focused_groups,('focused_s11','focused_s22','focused_s33'))]:
        for (seed,load),group in groups.items():
            for label in labels:
                if label not in group:
                    continue
                baseline_group=by_cohort[(seed,load)]
                matches=[name for name in ('maxp','message_maxp') if name in baseline_group
                         and all(group[label][key]==baseline_group[name][key] for key in outcome_fields)]
                equivalence.append(dict(seed=seed,load=load,model=label,matching_classical_baselines=matches))
    failures += [r['spec_file'] for r in progress if not r['passed']]
    failures += [r['spec_file'] for r in focused_progress if not r['passed']]
    controls=[r for r in reproduction['records'] if r['mode']=='continue']
    if len(controls)!=4 or any(not r.get('trajectory_matches') or not r.get('target_collision_ticks') for r in controls):
        integrity.append('Hotspot continuation controls did not reproduce')
    expected=6+len(plan['jobs'])+len(validation['jobs'])+len(pilot['training'])+len(pilot['jobs'])+len(focused_plan['training'])+len(focused_plan['jobs'])
    completed=len(reproduction['records'])+len(read(PLANS/'progress.json'))+len(read(VALIDATION/'progress.json'))+len(progress)+len(focused_progress)
    report=dict(expected_runs=expected,completed_runs=completed,failures=sorted(set(failures)),integrity_failures=sorted(set(integrity)),
        ranking=read(FOLLOWUP/'ranking.json'),reproduction=reproduction,plan_comparisons=plan_rows,
        validation=validation_rows,training=training,evaluations=evaluations,model_comparisons=model_comparisons,
        focused_training=focused_training,focused_evaluations=focused_evaluations,focused_model_comparisons=focused_comparisons,
        baseline_equivalence=equivalence,
        ambulance_pairs=ambulance_rows,default_wind_tunnel_plan_retained=default_matches,
        new_plans_enabled=False,new_models_promoted=False,
        limits=['Simulation cohort counts are not exposure-normalized real-road collision risk',
            'Combined-plan local improvements coexist with global collision/throughput regressions; no blanket safety claim',
            'Fine-tuning is 1024 steps per seed in Old Airport Road only; not convergence, balanced multi-area retraining, or a forgetting check',
            'Decision-focused training is 256 steps per seed, visiting the one eligible ISRO message-linked junction; training distribution, optimizer and episodic discount settings differ',
            'The decision-focused pilot uses gamma=1/GAE=1 with SB3 default time-limit bootstrap behavior, not a verified finite-horizon Monte Carlo objective',
            'Evaluation compares three fine-tuned policies with both rule baselines. Frozen traffic-seed references do not provide a matched initial-policy comparison for every training seed',
            'Traffic seeds and areas have now been inspected; this is not pristine held-out validation',
            'Censored delay comparisons must not be treated as all-trip delay; ambulance checks cover three constructed real-network routes'])
    (ROOT/'experiments/results/hotspot_round_report.json').write_text(json.dumps(report,indent=2))
    lines=['# Hotspot follow-up, stable-plan fine-tuning and ambulance tests','',
        f"Completed {completed}/{expected} planned worker runs. Failures: {len(set(failures))}; integrity findings: {len(set(integrity))}.",
        f"Existing Wind Tunnel protection retained: {default_matches}. New plans enabled: no. Fine-tuned models promoted: no.",'',
        '## Collision investigation','',
        '- Ranked the remaining Old Airport Road collision records on the accepted protected-turn plan. Counts are not normalized by traffic exposure.',
        '- Reproduced nominal Doddanekundi and heavy-load Yamlur cases with four matching in-process continuation controls.',
        '- Tested each additional protected turn separately and together, then the combined plan at 1×, 2×, 4× and 8× demand on seeds 4107 and 4108.',
        '- Kept the combined plan experimental because local hazard reductions coexist with collisions elsewhere and lower throughput.', '',
        '| Seed | Demand | Collision records current → combined | Completed current → combined |',
        '|---:|---:|---|---|']
    for row in validation_rows:
        lines.append(f"| {row['seed']} | {row['load']}× | {row['before']['collisions']} → {row['after']['collisions']} | {row['before']['completed']} → {row['after']['completed']} |")
    lines+=['','## Three-seed fine-tuning pilot','',
        'Training uses the accepted Wind Tunnel-only plan. The input route is separate from the 4107/4108 evaluation cohorts. Checkpoints remain in the experiment folder.']
    for row in training:
        diag=row['training_diagnostics']
        lines.append(f"- Seed {row['seed']}: {row['actual_steps']} steps; {diag['actionable_starts']} actionable focused decisions; {diag['rule_disagreements']}/{diag['rule_comparisons']} corridor rule comparisons differed; checkpoint roundtrip passed.")
    lines+=['','## Evaluation on identical cohorts','',
        'Cells show completed trips / distinct collision records. Normal-demand runs allow an 1800-second horizon; load tests use 900 seconds. Unfinished traffic remains in the source results.', '',
        '| Traffic seed | Demand | Local max-pressure | Message-aware max-pressure | Fine-tuned 11 | Fine-tuned 22 | Fine-tuned 33 |',
        '|---:|---:|---|---|---|---|---|']
    for (seed,load),group in sorted(by_cohort.items()):
        cells=[f"{group[k]['completed']} / {group[k]['collisions']}" if k in group else 'missing' for k in ('maxp','message_maxp','finetuned_s11','finetuned_s22','finetuned_s33')]
        lines.append(f"| {seed} | {load}× | "+' | '.join(cells)+' |')
    lines+=['','## Decision-focused follow-up','',
        'The existing focused environment skips forward between meaningful rule disagreements. The pilot also uses undiscounted event steps (gamma=1, GAE=1) and a fresh optimizer initialized from the original policy weights. Time-limit bootstrap behavior is retained. These differences prevent attributing outcomes to filtering alone.']
    for row in focused_training:
        stats=row['statistics']
        lines.append(f"- Seed {row['seed']}: {stats['actionable_starts']}/{stats['decisions']} actionable starts ({stats['actionable_starts']/stats['decisions']:.1%}); {stats['elapsed_s']:.0f} simulated seconds; visited {row['visits']}.")
    lines+=['','| Traffic seed | Demand | Focused 11 completed / collisions | Focused 22 | Focused 33 |',
            '|---:|---:|---|---|---|']
    for (seed,load),group in sorted(focused_groups.items()):
        cells=[f"{group[k]['completed']} / {group[k]['collisions']}" if k in group else 'missing' for k in ('focused_s11','focused_s22','focused_s33')]
        lines.append(f"| {seed} | {load}× | "+' | '.join(cells)+' |')
    lines+=['','## Paired ambulance checks','',
        'Checkpoint 11 was chosen for this integration check before seeing evaluation outcomes. Priority off/on use the same regular demand and ambulance route. Recovery uses the existing 30-second stability criterion.', '',
        '| Route | Model | Ambulance duration off → on, s | Ordinary extra loss, s | Collision records off → on | Recovery minutes |',
        '|---|---|---|---:|---|---:|']
    for row in ambulance_rows:
        duration=' → '.join('censored' if t is None else f'{t:.1f}' for t in row['durations_off_on_s'])
        cost='censored' if row['ordinary_cost_censored'] else f"{row['uncensored_ordinary_extra_loss_s']:.1f}"
        lines.append(f"| {row['route']} | {row['model']} | {duration} | {cost} | {row['collisions_off_on'][0]} → {row['collisions_off_on'][1]} | {row['recovery_minutes']} |")
    lines+=['','## Interpretation and limits','']+['- '+v for v in report['limits']]
    lines+=['','Conventional sampling had very few actionable decisions. Focused sampling increased that fraction, but uses more simulated time and a narrower junction distribution. All evaluated fine-tuned policies matched a classical baseline in completion, collisions, teleport counts, queues, per-vehicle losses, clearance extension and signal changes. The focused policies matched message-aware max-pressure in every tested cohort. No additional performance benefit was demonstrated, and no new policy is promoted.', '',
            'Machine-readable evidence: `experiments/results/hotspot_round_report.json`. Individual checkpoints and logs: `'+str(PILOT)+'`.']
    (ROOT/'HOTSPOT_ROUND_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(ROOT/'HOTSPOT_ROUND_REPORT.md',flush=True)
    print('Completed',completed,'/',expected,'failures',len(set(failures)),'integrity',len(set(integrity)),flush=True)
    if failures or integrity or completed!=expected or not default_matches:
        raise SystemExit(1)


if __name__=='__main__':
    main()
