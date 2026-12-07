"""Matched mixed-traffic geometry comparison on two previously affected seeds."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--worker', action='store_true')
    ap.add_argument('--seed', type=int)
    ap.add_argument('--variant')
    ap.add_argument('--routes', type=Path)
    ap.add_argument('--output', type=Path)
    args = ap.parse_args()
    if args.worker:
        os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios' / args.variant / 'corridor.yaml')
        sys.path.insert(0, str(ROOT / 'src'))
        from saarathi.runner import run
        result = run('maxp', 700, seed=args.seed, routes=args.routes,
                     label=f'mixed_geometry_{args.variant}_s{args.seed}')
        result.update(seed=args.seed, variant=args.variant, behavior='active mixed traffic')
        args.output.write_text(json.dumps(result, indent=2))
        return
    folder = ROOT / 'experiments/results/old_airport_road/compound_mixed_validation'
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in (104, 105):
        build = subprocess.run([sys.executable, 'experiment_compound_junction.py',
                                '--seed', str(seed), '--mixed'], cwd=ROOT,
                               capture_output=True, text=True)
        (folder / f'build_s{seed}.log').write_text(build.stdout + build.stderr)
        build.check_returncode()
        for variant in ('old_airport_road', 'old_airport_compound_experiment'):
            route = (ROOT / f'experiments/results/old_airport_road/paired_evaluation/s{seed}_d1.0/shared.rou.xml'
                     if variant == 'old_airport_road' else ROOT / 'scenarios/old_airport_compound_experiment/repaired.rou.xml')
            output = folder / f'{variant}_s{seed}.json'
            process = subprocess.run([sys.executable, __file__, '--worker', '--seed', str(seed),
                '--variant', variant, '--routes', str(route), '--output', str(output)],
                cwd=ROOT, capture_output=True, text=True)
            output.with_suffix('.log').write_text(process.stdout + process.stderr)
            row = (json.loads(output.read_text()) if process.returncode == 0 else
                   dict(seed=seed, variant=variant, status='failed'))
            rows.append(row)
            (folder / 'results.json').write_text(json.dumps(rows, indent=2))
            print(json.dumps({k: row.get(k) for k in ('seed', 'variant', 'completed_trips',
                'delay_s', 'collisions', 'junction_collisions', 'emergency_stops', 'status')}), flush=True)


if __name__ == '__main__':
    main()
