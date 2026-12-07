"""Honest pilot summary: paired traffic seeds, training seeds not independent traffic."""
import json
from pathlib import Path
import statistics as st

ROOT = Path(__file__).resolve().parent / 'experiments/results'


def paired_summary(values):
    mean = st.mean(values)
    half = 2.776 * st.stdev(values) / len(values)**0.5 if len(values) == 5 else None
    return dict(traffic_seeds=len(values), differences=values, mean=mean,
                exploratory_95_t_interval=[mean-half, mean+half] if half is not None else None)


def main():
    folder = ROOT / 'multi_area/training'
    rows = json.loads((folder / 'progress.json').read_text())
    held = [r for r in rows if r['mode'] == 'held_out_runtime_check']
    assert len(rows) == 117 and len(held) == 90, 'Batch incomplete'
    assert not any(r.get('status') == 'failed' for r in rows), 'Failed stages present'
    results = []
    for demand in (0.6, 1.0):
        subset = [r for r in held if r['demand'] == demand]
        for seed in range(9001, 9006):
            hashes = {r['routes_sha256'] for r in subset if r['eval_seed'] == seed}
            assert len(hashes) == 1, 'Paired route mismatch'
        for baseline in ('maxp', 'message_maxp'):
            comparisons = {}
            for metric in ('completed', 'completed_delay_s', 'running', 'insertion_backlog', 'collision_events'):
                differences = []
                for seed in range(9001, 9006):
                    ppo = [r[metric] for r in subset if r['eval_seed'] == seed and r['controller'] == 'ppo']
                    base = [r[metric] for r in subset if r['eval_seed'] == seed and r['controller'] == baseline]
                    assert len(ppo) == len(base) == 3
                    assert len(set(base)) == 1, 'Baseline varied across repeated training-seed runs'
                    differences.append(st.mean(ppo) - base[0])
                comparisons[metric] = paired_summary(differences)
            results.append(dict(demand=demand, baseline=baseline, direction='PPO minus baseline', metrics=comparisons))
    forgetting = []
    for seed in (11,22,33):
        for area in ('old_airport_road','trinity','silk_board'):
            reports = {}
            for tag in ('reference','final'):
                filename = folder / f's{seed}_eval_{area}_ppo_{tag}_e9001_d1.0.json'
                reports[tag] = json.loads(filename.read_text())
            assert reports['reference']['routes_sha256'] == reports['final']['routes_sha256']
            forgetting.append(dict(seed=seed, area=area, changes={m: reports['final'][m]-reports['reference'][m]
                for m in ('completed','completed_delay_s','collision_events')}))
    ambulance = []
    for report in sorted((ROOT / 'ambulance_validation').glob('*/results.json')):
        data = json.loads(report.read_text())
        runs = data.pop('runs')
        data['collision_events'] = [r['metrics']['collisions']+r['metrics']['junction_collisions'] for r in runs]
        data['ordinary_delay_comparison_censored'] = any(r['regular_unfinished'] for r in runs)
        ambulance.append(data)
    output = dict(completed_stages=len(rows), held_out_runs=len(held), paired_results=results,
        forgetting_checks=forgetting, ambulance_cases=ambulance,
        limitations=['Five paired traffic seeds; training-seed averages are not 15 independent observations',
            'Exploratory intervals, uncorrected for multiple comparisons',
            'Fixed 700-second evaluation without demand cutoff/drain',
            'Held-out collisions unresolved; timing shell does not guarantee collision-free driving',
            'Sequential training/evaluation distribution differs; 1024 steps per area is preliminary',
            'Ambulance recovery uses a provisional corridor-wide 30-second stability criterion',
            'Ordinary-traffic loss includes truncated unfinished trips where flagged'])
    (ROOT / 'part_b_validation_summary.json').write_text(json.dumps(output, indent=2))
    for r in results:
        print('PAIRED',r['demand'],r['baseline'],{m:round(v['mean'],3) for m,v in r['metrics'].items()})
    print('FORGETTING',json.dumps(forgetting))
    print('AMBULANCE',len(ambulance),'cases;',sum(x['ordinary_delay_comparison_censored'] for x in ambulance),'with censored ordinary delay')


if __name__ == '__main__':
    main()
