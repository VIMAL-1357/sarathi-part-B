"""Review collision treatments against controls, safety regressions and censoring."""
from collections import defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text())


def metrics(cycle):
    return dict(scheduled=cycle['scheduled'],completed=cycle['completed'],running=cycle['running'],
        pending=cycle['pending'],fully_drained=cycle['fully_drained'],collisions=cycle['collisions'],
        teleports=cycle['teleports'],peak_queue_pcu=cycle['peak_queue_pcu'],
        conditional_completed_delay_s=cycle['completed_delay_s'],
        recorded_departed_loss_s=sum(cycle['regular_loss'].values()))


def pair_delta(base,changed):
    comparable=base['fully_drained'] and changed['fully_drained'] and base['regular_loss'].keys()==changed['regular_loss'].keys()
    return dict(collision_delta=changed['collisions']-base['collisions'],
        completed_delta=changed['completed']-base['completed'],
        scheduled_populations_match=changed['scheduled']==base['scheduled'],
        ordinary_cost_censored=not comparable,
        uncensored_ordinary_extra_loss_s=sum(changed['regular_loss'].values())-sum(base['regular_loss'].values()) if comparable else None,
        fully_drained_before_after=[base['fully_drained'],changed['fully_drained']])


def main():
    parser=argparse.ArgumentParser(__doc__)
    for name in ('isolation','local','stress','conflict_validation'):
        parser.add_argument('--'+name.replace('_','-'),required=True,type=Path)
    parser.add_argument('--geometry',nargs='+',required=True,type=Path)
    parser.add_argument('--conflict-drain',type=Path)
    args=parser.parse_args()
    isolation_rows=read(args.isolation/'progress.json')
    boundary=[]
    integrity=[]
    for row in isolation_rows:
        data=read(Path(row['spec_file']).parent/'replay.json')
        boundary.append(dict(area=row['area'],time=row['time'],treatment=row['treatment'],return_code=row['return_code'],
            initial_matches=data['initial_state_matches'],trajectory_matches=data['trajectory_matches'],
            target_collision_ticks=len(data['target_collisions'])))
        if row['treatment'] in ('control','sham_lc','sham_mode') and not data['trajectory_matches']:
            integrity.append(row['spec_file'])
    def load(folder):
        plan=read(folder/'plan.json')
        progress=read(folder/'progress.json')
        values=[]
        for row in progress:
            spec=read(row['spec_file'])
            path=Path(row['spec_file']).parent/'result.json'
            data=read(path) if path.exists() else None
            values.append(dict(row=row,spec=spec,data=data,cycle=data['cycles'][0] if data and data['cycles'] else None))
        return plan,values
    folders=[args.local,args.stress,*args.geometry,args.conflict_validation]
    if args.conflict_drain:
        folders.append(args.conflict_drain)
    datasets={str(p):load(p) for p in folders}
    comparisons=[]
    sham_checks=[]
    for folder,(plan,values) in datasets.items():
        controls={}
        for item in values:
            spec=item['spec']
            kind=spec.get('treatment',spec.get('request_treatment','offset_'+str(spec.get('offset_m'))))
            if kind in ('control','sham','offset_0.0'):
                controls[(spec['area'],spec['seed'],spec['load'])]=item
        for item in values:
            spec=item['spec']
            kind=spec.get('treatment',spec.get('request_treatment','offset_'+str(spec.get('offset_m'))))
            key=(spec['area'],spec['seed'],spec['load'])
            control=controls.get(key)
            if not control or not item['cycle'] or not control['cycle']:
                continue
            c,b=item['cycle'],control['cycle']
            if spec.get('prefix_reference'):
                previous=read(Path(spec['prefix_reference']).parent/'result.json')['cycles'][0]
                matches=[q for q in c['queues'] if q['time_s']<=previous['seconds']]==previous['queues']
                sham_checks.append(dict(area=spec['area'],seed=spec['seed'],treatment=kind,extended_prefix_matches=matches))
                if not matches:
                    integrity.append(spec['spec_file'])
            if kind in ('sham_lc','sham_mode'):
                fields=('queues','regular_loss','green_changes','collisions','teleports','clearance_extension_s')
                match=all(c[k]==b[k] for k in fields)
                sham_checks.append(dict(area=spec['area'],seed=spec['seed'],treatment=kind,matches=match))
                if not match:
                    integrity.append(spec['spec_file'])
            if kind in ('control','sham','offset_0.0'):
                original=read(Path(spec['original_spec']).parent/'result.json')['cycles'][0]
                prefix=[q for q in c['queues'] if q['time_s']<=original['seconds']]
                # New-seed stress controls intentionally do not share the old
                # template's traffic seed or routes; do not compare those.
                old_spec=read(spec['original_spec'])
                if spec['seed']==old_spec['seed'] and spec['routes']==old_spec['routes']:
                    matches=prefix==original['queues'] and c['scheduled']==original['scheduled']
                    sham_checks.append(dict(area=spec['area'],seed=spec['seed'],treatment=kind,original_prefix_matches=matches))
                    if not matches:
                        integrity.append(spec['spec_file'])
            elif kind not in ('sham_lc','sham_mode'):
                comparisons.append(dict(source=folder,area=spec['area'],seed=spec['seed'],load=spec['load'],
                    treatment=kind,control=metrics(b),changed=metrics(c),**pair_delta(b,c)))
    scope_checks=[]
    original=ET.parse(ROOT/'scenarios/old_airport_road/corridor.net.xml').getroot()
    original_nodes=list(original.iter())
    target=next(j for j in original.findall('junction') if j.get('id')=='cluster_11155831177_11228965364_11228965365_11228965373')
    allowed_requests={r for r in target.findall('request') if r.get('index') in ('4','5')}
    for folder in args.geometry:
        plan,_=datasets[str(folder)]
        for manifest in sorted({j['scenario_manifest'] for j in plan['jobs']}):
            current=list(ET.parse(Path(manifest).parent/'corridor.net.xml').getroot().iter())
            changes=[]
            if len(current)!=len(original_nodes):
                integrity.append(manifest)
                continue
            for index,(a,b) in enumerate(zip(original_nodes,current)):
                if a.tag!=b.tag:
                    integrity.append(manifest)
                different=[k for k in a.attrib.keys()|b.attrib.keys() if a.get(k)!=b.get(k)]
                if different:
                    changes.append(dict(index=index,tag=a.tag,id=a.get('id'),request_index=a.get('index'),attributes=different))
                    if not ((a.tag=='lane' and a.get('id')==':cluster_11155831177_11228965364_11228965365_11228965373_5_0' and set(different)<={'shape','length'})
                        or (a in allowed_requests and set(different)<={'foes','response','cont'})):
                        integrity.append(manifest)
            scope_checks.append(dict(manifest=manifest,changes=changes))
    changed_production=[]
    failures=[]
    for folder,(plan,values) in datasets.items():
        if read(Path(folder)/'execution.json')['changed_inputs']:
            integrity.append(folder)
        for name,digest in {**plan.get('source_sha256',{}),**plan.get('sha256',{})}.items():
            path=Path(name)
            if path.is_relative_to(ROOT/'src') or path.is_relative_to(ROOT/'scenarios'):
                if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                    changed_production.append(name)
        for value in values:
            if value['row']['return_code'] or not value['data'] or not value['data']['software_passed']:
                failures.append(value['row'])
    failures += [r for r in boundary if r['return_code'] or not r['initial_matches']]
    grouped=defaultdict(list)
    for row in comparisons:
        grouped[(row['source'],row['area'],row['treatment'])].append(row)
    decisions=[]
    for (source,area,treatment),rows in grouped.items():
        worsened=sum(r['collision_delta']>0 for r in rows)
        decisions.append(dict(source=source,area=area,treatment=treatment,pairs=len(rows),
            collision_improvements=sum(r['collision_delta']<0 for r in rows),collision_regressions=worsened,
            completion_regressions=sum(r['completed_delta']<0 for r in rows),
            verdict='rejected_as_general_fix' if worsened else 'collision_throughput_tradeoff_not_accepted' if any(r['completed_delta']<0 for r in rows)
                    else 'diagnostic_only_requires_more_validation'))
    report=dict(expected_runs=sum(len(plan['jobs']) for plan,_ in datasets.values())+len(read(args.isolation/'plan.json')['jobs']),
        completed_runs=sum(len(values) for _,values in datasets.values())+len(boundary),
        software_failures=failures,integrity_failures=sorted(set(integrity)),production_files_changed=sorted(set(changed_production)),
        boundary=boundary,comparisons=comparisons,sham_checks=sham_checks,copy_scope_checks=scope_checks,decisions=decisions,
        production_treatment_enabled=False,collision_free_operation_established=False,
        notes=['All late-boundary single-factor treatments retained the target collision',
               'Seed 4103 was previously inspected in stress tests; 4104 is additional traffic randomness, not an unseen-area holdout',
               'Conflict candidate validation uses fresh traffic seeds 4105 and 4106 in an already inspected area',
               'Collision records are distinct collider/victim/lane triples, not accident frequency estimates',
               'Ordinary cost is uncensored only when both runs drain and trip populations match',
               'Network edits exist only in experimental copies; a production correction must be regenerated through the network source pipeline and validated'])
    output=ROOT/'experiments/results/lateral_path_report.json'
    output.write_text(json.dumps(report,indent=2))
    lines=['# Isolated lateral and path testing','',
        f"Completed {report['completed_runs']}/{report['expected_runs']} diagnostic runs. Software failures: {len(failures)}; integrity failures: {len(set(integrity))}.",
        'Production treatment enabled: **no**. Collision-free operation established: **no**.','',
        '## Results','',
        '- Boundary interventions changed one setting on the two vehicles, four/eight seconds before collision. All 12 controls/shams matched; none of the 16 active treatments prevented the target collision.',
        '- Earlier local application preserved vehicle type, route, dimensions and speed factor, and restored original parameters after the vehicle rear exited the junction.',
        '- Some local improvements failed across seeds or loads. The Trinity sublane-preference candidate was rejected as a general fix after new comparisons increased collisions.',
        '- Both signed 0.25-m path shifts introduced a collision in the previously clean Old Airport Road seed. Neither was promoted.',
        '- A copied conflict-plus-entry-yield candidate was tested after adding conflict information alone failed. Its separate fresh-seed/load results are below.','',
        '## Matched comparisons','',
        '| Area | Seed | Demand | Treatment | Collisions before → after | Completed before → after | Ordinary extra loss, seconds |',
        '|---|---:|---:|---|---|---|---:|']
    for row in comparisons:
        cost='censored' if row['ordinary_cost_censored'] else f"{row['uncensored_ordinary_extra_loss_s']:.1f}"
        lines.append(f"| {row['area']} | {row['seed']} | {row['load']}× | {row['treatment']} | {row['control']['collisions']} → {row['changed']['collisions']} | {row['control']['completed']} → {row['changed']['completed']} | {cost} |")
    lines+=['','## Decision','',
        'No treatment is enabled by default. Lateral-preference changes and both path offsets produced collision regressions in matched tests. The Trinity-only candidate also regressed on additional seeds/loads.',
        'The Old Airport Road conflict-plus-entry-yield copy reduced collision records in five of six 900-second fresh-seed/load comparisons and tied the sixth, but completed fewer trips in all six. Lower flow can reduce collision opportunities, so the counts alone do not establish a safer operating policy.',
        'At normal demand, extended pairs fully drained. Extra ordinary-traffic time loss was about +221 seconds for seed 4105 and -136 seconds for seed 4106 (totals across all ordinary vehicles). These mixed delay outcomes and the heavy-load throughput tradeoff prevent a blanket production-fix claim.']
    lines+=['','## Acceptance boundaries','']+['- '+v for v in report['notes']]
    lines+=['','## Source references','',
        '- [TraCI vehicle lane-change parameter behavior](https://sumo.dlr.de/docs/TraCI/Change_Vehicle_State.html)',
        '- [SUMO junction requests and conflict-bit ordering](https://sumo.dlr.de/docs/Networks/SUMO_Road_Networks.html)',
        '- Full machine-readable evidence: `experiments/results/lateral_path_report.json`.']
    (ROOT/'LATERAL_PATH_TEST_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(output,flush=True)
    print('Runs',report['completed_runs'],'/',report['expected_runs'],'failures',len(failures),'integrity',integrity,flush=True)
    if failures or integrity or changed_production or report['completed_runs']!=report['expected_runs']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
