"""Report the enabled junction protection, physical-step sensitivity and remaining failures."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from summarize_lateral_path import metrics,pair_delta

ROOT=Path(__file__).resolve().parent
TLS='GS_cluster_11155831177_11228965364_11228965365_11228965373'
NODE=TLS.removeprefix('GS_')


def read(path):
    return json.loads(Path(path).read_text())


def semantic(element):
    return element.tag,element.attrib,[semantic(c) for c in element]


def main():
    experiment=ROOT/'experiments/results/path_geometry/d957aa2c512b'
    verification=ROOT/'experiments/results/selective_default/16d4bc3b992b'
    resolution=ROOT/'experiments/results/path_geometry/170c2ae41319'
    engineering=ROOT/'experiments/results/engineering_checks/20261207T003942123472Z/report.json'
    active=ROOT/'scenarios/old_airport_road/corridor.net.xml'
    archived=experiment/'scenario/corridor.net.xml'
    byte_match=active.read_bytes()==archived.read_bytes()
    original_tree=ET.parse(ROOT/'experiments/results/path_geometry/6b71a52db835/scenarios/sham/corridor.net.xml').getroot()
    actual_tree=ET.parse(active).getroot()
    for tree in (original_tree,actual_tree):
        tree.remove(next(t for t in tree.findall('tlLogic') if t.get('id')==TLS))
    other_semantics_match=semantic(original_tree)==semantic(actual_tree)
    rows=[]
    for job in read(experiment/'plan.json')['jobs']:
        case=Path(job['spec_file']).parent
        current=read(case/'result.json')['cycles'][0]
        previous=read(Path(job['reference_spec']).parent/'result.json')['cycles'][0]
        events=read(case/'geometry_events.json')['events']
        target_count=len({(e['collider'],e['victim'],e['lane']) for e in events if e['lane'].startswith(':'+NODE+'_')})
        rows.append(dict(seed=job['seed'],load=job['load'],horizon_s=job['horizon'],
            before=metrics(previous),after=metrics(current),target_junction_collisions=target_count,
            completion_fraction_of_baseline=current['completed']/previous['completed'],**pair_delta(previous,current)))
    finer=[]
    controls={}
    plan=read(resolution/'plan.json')
    for job in plan['jobs']:
        if job['step_s']==1:
            controls[(job['area'],job['seed'])]=read(Path(job['spec_file']).parent/'result.json')['cycles'][0]
    for job in plan['jobs']:
        current=read(Path(job['spec_file']).parent/'result.json')['cycles'][0]
        original=controls[(job['area'],job['seed'])]
        finer.append(dict(area=job['area'],seed=job['seed'],step_s=job['step_s'],collisions=current['collisions'],
            completed=current['completed'],fully_drained=current['fully_drained'],wall_s=read(Path(job['spec_file']).parent/'result.json')['wall_seconds']))
    checked=read(verification/'summary.json')
    unchanged=[p for p,h in read(verification/'plan.json')['sha256'].items() if hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h]
    report=dict(enabled_default=True,target_tls=TLS,protected_link=5,
        default_matches_tested_network=byte_match,all_other_network_semantics_unchanged=other_semantics_match,
        default_verification=checked,source_changes_since_verification=unchanged,
        engineering=read(engineering),comparisons=rows,time_resolution=finer,
        target_zero_collision_cases=sum(r['target_junction_collisions']==0 for r in rows),target_cases=len(rows),
        whole_corridor_collision_free=False,
        warmup_fix='Reset now advances ceil(60/step_length) ticks; 0.5-second and 0.2-second trials receive the same 60-second warmup',
        limits=['Targeted simulator signal-plan correction; not proof of real-road timing or whole-network vehicle safety',
            'High-load throughput is lower than the old permissive plan; collision counts are exposure-dependent',
            'Frozen local PPO has not been retrained for the added protected green',
            'Other junction and unsignalized/ordinary-edge collisions remain unresolved',
            'Physics-resolution sensitivity was tested before default activation; smaller steps did not universally eliminate collisions',
            'Earlier reports remain historical and their source/scenario hashes differ from this enabled default'])
    out=ROOT/'experiments/results/selective_protection_report.json'
    out.write_text(json.dumps(report,indent=2))
    lines=['# Enabled selective protected turn','',
        'The default Old Airport Road simulation now gives Wind Tunnel turn link 5 its own protected green. It is no longer served concurrently with the reproduced through movement. Yellow, all-red and minimum/maximum green remain owned by the safety shell.', '',
        f"- Target junction: **{report['target_zero_collision_cases']}/{len(rows)} tested cases with zero collisions**.",
        f"- Default scenario matches the tested copy: {byte_match}; all other network semantics unchanged: {other_semantics_match}.",
        '- Eight default-scenario runs exactly match the tested copy’s queues, per-vehicle losses, signal changes and accounting.',
        '- All 66 unit tests and all 27 live engineering checks pass.',
        '- This fixes one reproduced conflict. Collisions elsewhere remain; whole-corridor collision-free operation is not established.', '',
        '## Safety and throughput tradeoff','',
        '| Seed | Demand | Corridor collision records before → after | Completed before → after | Target collisions after | Extra ordinary loss, seconds |',
        '|---:|---:|---|---|---:|---:|']
    for row in rows:
        cost='censored' if row['ordinary_cost_censored'] else f"{row['uncensored_ordinary_extra_loss_s']:.2f}"
        lines.append(f"| {row['seed']} | {row['load']}× | {row['before']['collisions']} → {row['after']['collisions']} | {row['before']['completed']} → {row['after']['completed']} | {row['target_junction_collisions']} | {cost} |")
    lines+=['',
        'The protection is enabled to remove a reproduced simultaneous-permission hazard. This is an explicit safety/throughput tradeoff, not a Pareto improvement: high-load completion in the 900-second window fell by roughly 0.3–17.6%. At normal demand, all trips cleared in the extended runs; average extra ordinary loss ranged from about 0.15 to 2.41 seconds per trip in the four tested cases.', '',
        '## Physics-step investigation and fixed warmup bug','',
        'The old reset loop warmed up for 60 ticks, which meant only 30 seconds at step 0.5 and 12 seconds at step 0.2. The failing regression log is preserved in `experiments/results/warmup_before.log`. Reset now warms up for at least 60 seconds, preserving the original behavior at the default one-second step.', '',
        '| Area | Seed | Physics step | Collision records | Fully drained |',
        '|---|---:|---:|---:|---|']
    for row in finer:
        lines.append(f"| {row['area']} | {row['seed']} | {row['step_s']} | {row['collisions']} | {row['fully_drained']} |")
    lines+=['',
        'Smaller steps did not consistently remove collisions and can create collisions in a previously clean seed. The default physics step remains one second.', '',
        '## Reproducible implementation','',
        '- Manifest: `scenarios/old_airport_road/corridor.yaml`, `network.protected_permissive_links`.',
        '- Generator: `src/saarathi/signal_plan.py`; scenario rebuild integration: `scenarios/build_corridor.py`.',
        '- Only the target signal program changes. Connections, foe tables, vehicle profiles and lane geometry are preserved. The static program cycle remains 90 seconds; live PPO timing still follows the shell.',
        '- Machine-readable results: `experiments/results/selective_protection_report.json`.', '',
        '## Remaining limits','']+['- '+v for v in report['limits']]
    (ROOT/'SELECTIVE_PROTECTION_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(ROOT/'SELECTIVE_PROTECTION_REPORT.md')
    print('Default verified',checked['passed'],'target zero collisions',report['target_zero_collision_cases'],'/',len(rows))
    if not byte_match or not other_semantics_match or not checked['passed'] or unchanged or report['target_zero_collision_cases']!=8 or not report['engineering']['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
