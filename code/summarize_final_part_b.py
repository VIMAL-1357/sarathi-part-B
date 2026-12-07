"""Ten-seed paired intervals, with training seeds averaged within traffic seed."""
import argparse
import json
from pathlib import Path
import statistics


def paired(values):
    mean = statistics.mean(values) if values else None
    half = 2.2621571627409915 * statistics.stdev(values) / len(values)**.5 if len(values) == 10 else None
    return dict(paired_traffic_seeds=len(values), mean=mean,
                interval_95=[mean-half, mean+half] if half is not None else None, differences=values)


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    plan = json.loads((args.folder / 'plan.json').read_text())
    rows = json.loads((args.folder / 'progress.json').read_text())
    good = [r for r in rows if r['status'] == 'complete']
    comparisons, quality = [], []
    for load in plan['loads']:
        for baseline in ('maxp', 'message_maxp'):
            differences = {key:[] for key in ('completed', 'completed_fraction', 'completed_delay_s', 'running', 'collision_events', 'teleports')}
            for seed in plan['traffic_seeds']:
                group = [r for r in good if r['traffic_seed'] == seed and r['demand'] == load]
                ppo = [r['result'] for r in group if r['controller'] == 'ppo']
                base = [r['result'] for r in group if r['controller'] == baseline]
                if len(ppo) != 3 or len(base) != 1:
                    continue
                if len({r['routes_sha256'] for r in [*ppo, *base]}) != 1 or len({r['scheduled_vehicles'] for r in [*ppo,*base]}) != 1:
                    quality.append(dict(seed=seed, demand=load, baseline=baseline, issue='Pairing mismatch'))
                    continue
                for metric in differences:
                    value = lambda r: r['completed'] / max(1, r['scheduled_vehicles']) if metric == 'completed_fraction' else r[metric]
                    differences[metric].append(statistics.mean(value(r) for r in ppo) - value(base[0]))
            comparisons.append(dict(demand=load, baseline=baseline, direction='PPO training-seed mean minus baseline',
                                    metrics={k:paired(v) for k,v in differences.items()}))
    outcomes = []
    for controller, training_seed in [('maxp',None), ('message_maxp',None), ('ppo',11), ('ppo',22), ('ppo',33)]:
        group = [r['result'] for r in good if r['controller'] == controller and r['training_seed'] == training_seed]
        outcomes.append(dict(controller=controller, training_seed=training_seed, runs=len(group),
                             rule_choice_counts=[sum(r.get('choices', [0,0])[i] for r in group) for i in (0,1)],
                             undrained=sum(not r['fully_drained'] for r in group),
                             collision_runs=sum(r['collision_events'] > 0 for r in group),
                             teleport_runs=sum(r['teleports'] > 0 for r in group)))
    report = dict(expected_jobs=plan['expected_jobs'], recorded_jobs=len(rows), operationally_complete=len(good),
                  protocol_complete=len(good) == plan['expected_jobs'] and not quality,
                  pairing_errors=quality, paired_results=comparisons, outcomes=outcomes,
                  stress_runs=sum(not r['result']['fully_drained'] or r['result']['collision_events'] > 0 or r['result']['teleports'] > 0 for r in good),
                  limitations=[plan['scope'], plan['stress_policy'],
                    'Completed-delay intervals describe only arriving trips; no uncensored all-vehicle travel-time ranking is claimed',
                    'Ten simulator/traffic seeds; training-seed means are not thirty independent observations',
                    'Intervals are marginal and unadjusted for multiple comparisons',
                    '1024 training steps per area are preliminary; no extra policy tuning on Domlur',
                    'This evaluates Part B against its two rule baselines, not the complete Part A controller/robustness/field program'])
    (args.folder / 'summary.json').write_text(json.dumps(report, indent=2))
    print('Protocol complete:', report['protocol_complete'], 'runs:', len(good), 'stress outcomes:', report['stress_runs'])
    print('Summary:', args.folder / 'summary.json')


if __name__ == '__main__':
    main()
