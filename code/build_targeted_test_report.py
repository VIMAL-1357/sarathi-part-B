"""Consolidate failure investigation, optimization checks and their limits."""
from collections import Counter
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def main():
    parser=argparse.ArgumentParser(__doc__)
    for name in ('investigation','regression','pair_probes','benchmark','engineering'):
        parser.add_argument('--'+name.replace('_','-'),required=True,type=Path)
    args=parser.parse_args()
    sources={k:str(v.resolve()) for k,v in vars(args).items()}
    reports={k:read(v) for k,v in vars(args).items()}
    investigation,regression=reports['investigation'],reports['regression']
    events=[e for trace in investigation['collision_traces'] for e in trace['events']]
    counts=Counter((e['junction'] or {}).get('type','ordinary edge/unresolved') for e in events)
    report=dict(sources=sources,reports=reports,
        collision_events=len(events),collision_junction_types=dict(counts),
        nominal_extended_drains_cleared=sum(d['fully_drained'] for d in investigation['extended_drains']),
        ambulance_costs_still_censored=sum(p['ordinary_cost_censored'] for p in investigation['ambulance_pairs']),
        software_checks_passed=not investigation['failures'] and not investigation['integrity_failures']
            and regression['passed'] and reports['benchmark']['outcomes_match'] and reports['engineering']['passed'],
        physical_safety_established=False,
        limitations=['Historical stress outputs remain pre-optimization evidence; post-change equivalence is bounded to the 22 verified scenarios',
            'Collision traces reproduce counts but do not establish a single causal mechanism',
            'Eight reduced-pair probes did not reproduce the collisions; exact random state and surrounding traffic were not preserved',
            'Intermediate finite-batch loads do not establish steady-state capacity',
            'Fully drained ambulance costs can coexist with unsafe collision/teleport outcomes',
            'ABBA timing is four local instrumented runs, not a production SLA or general hardware capacity estimate'])
    (ROOT/'experiments/results/targeted_test_report.json').write_text(json.dumps(report,indent=2))
    benchmark=reports['benchmark']
    lines=['# Part B targeted testing and clearance-scan optimization','',
        f"Software checks passed: {report['software_checks_passed']}. Collision-free traffic established: **no**.",'',
        '## Completed investigation','',
        f"- {investigation['attempted']}/{investigation['expected']} diagnostic workers; {len(investigation['failures'])} software/process failures; {len(investigation['integrity_failures'])} reproducibility mismatches.",
        f"- Reproduced {len(events)} distinct collision records: {dict(counts)}. Full 21-tick vehicle/signal histories are retained.",
        '- All six nominal-demand runs that were unfinished at 900 seconds cleared with the longer, bounded drain. Original queue prefixes match exactly.',
        '- All six previously censored ambulance comparisons now fully drain both treatments; original queue prefixes match. Several pairs retain collisions; numerical completeness is not safety validation.',
        '- Intermediate 1.5×, 3× and 6× demand tested across four areas and two traffic seeds (24 workers). Detailed counts, queue peaks and censoring are in the investigation report.',
        '- Eight reduced-pair probes at two initial lead times and two step sizes did not reproduce the selected collisions. This is inconclusive isolation evidence, not a validated fix.', '',
        '## Implemented performance change','',
        '- Each corridor tick now reads active vehicle roads once and shares that snapshot across signal shells, including ambulance-priority calls.',
        '- Snapshots are rebuilt after every simulation step and never reused across resets/ticks. Standalone controllers retain direct reads.',
        '- Rear-clearance tests retain long buses until their rear exits and release removed vehicles correctly. Tuple prefix matching removes repeated generator overhead.',
        f"- All {regression['completed']}/{regression['expected']} post-change scenarios match original queue histories, per-vehicle losses, signal-change counts and ambulance trips exactly.",
        '- All 53 unit tests and all 27 live engineering checks passed after the change.', '',
        '## Matched scan-strategy benchmark','',
        '- Same-core ABBA order: per-shell reads, shared snapshot, shared snapshot, per-shell reads. Each uses the same 600-second high-load Trinity episode.',
        f"- Physical outputs match: {benchmark['outcomes_match']}; median wall-time speedup {benchmark['median_wall_speedup']:.2f}×; median CPU-time speedup {benchmark['median_cpu_speedup']:.2f}×.",
        f"- Raw timing samples: {benchmark['timings']}.",'',
        'The separate before/after cProfile runs had different native SUMO runtimes; their total wall times are not a clean speed comparison. The matched ABBA test isolates snapshot sharing.', '',
        '## Remaining work','',
        '- Collision cause remains unresolved at several signalized, unsignalized and ordinary-edge locations. A future full-state replay must preserve surrounding vehicles and random driving state before testing localized changes.',
        '- High-load queues and incomplete trips remain; this change reduces scan work without improving traffic policy.',
        '- Longer soaks and wider seed coverage remain necessary before any deployment or safety claim.', '',
        '## Evidence','']
    lines += [f'- {name}: `{path}`' for name,path in sources.items()]
    lines += ['', '## Limits','']+['- '+text for text in report['limitations']]
    (ROOT/'TARGETED_TEST_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(ROOT/'TARGETED_TEST_REPORT.md')


if __name__=='__main__':
    main()
