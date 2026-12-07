"""Bounded paired heavy-load checks of turning and cross-corridor ambulance routes."""
import datetime as dt
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

from summarize_ambulance_routes import assess

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--seed', type=int, default=206)
    parser.add_argument('--routes', nargs='+', choices=['r84', 'r49'], default=['r84', 'r49'])
    args = parser.parse_args()
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '_' + uuid.uuid4().hex[:8]
    folder = ROOT / 'experiments/results/priority_stress' / stamp
    folder.mkdir(parents=True)
    files = ['src/saarathi/emergency.py', 'src/saarathi/controllers.py', 'pilot_ambulance.py',
             'scenarios/corridor4/corridor.net.xml', 'scenarios/corridor4/vtypes.add.xml']
    hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files}
    environment = dict(os.environ, SAARATHI_SCENARIO=str(ROOT / 'scenarios/corridor4/corridor.yaml'))
    report = dict(started_utc=stamp, source_sha256=hashes, cases=[],
                  seed=args.seed, planned_routes=args.routes,
                  scope='Synthetic routes, load 0.6, one simulator seed; diagnostic stress checks')
    for route in args.routes:
        out = folder / route
        command = [sys.executable, 'pilot_ambulance.py', '--seed', str(args.seed), '--demand', '0.6',
                   '--route-id', route, '--max-seconds', '1800', '--output', str(out)]
        try:
            process = subprocess.run(command, cwd=ROOT, capture_output=True, encoding='utf-8',
                                     errors='replace', timeout=900, env=environment)
            code, log = process.returncode, process.stdout + process.stderr
        except subprocess.TimeoutExpired:
            code, log = -1, 'Paired run exceeded 900-second wall-clock limit'
        out.mkdir(exist_ok=True)
        (out / 'run.log').write_text(log, encoding='utf-8')
        row = dict(route_id=route, operational_success=code == 0)
        if code == 0:
            result = json.loads((out / 'results.json').read_text())
            row.update(assess(result), route_edges=result['ambulance_route_edges'],
                       ambulance_time_off_s=result['ambulance_time_off_s'],
                       ambulance_time_on_s=result['ambulance_time_on_s'],
                       extra_time_loss_s=result['extra_time_loss_s'], recovery_s=result['recovery_s'],
                       collisions=[r['metrics']['collisions'] for r in result['runs']],
                       junction_collisions=[r['metrics']['junction_collisions'] for r in result['runs']],
                       teleports=[r['metrics']['teleports'] for r in result['runs']])
        report['cases'].append(row)
        report['operational_success'] = all(r['operational_success'] for r in report['cases'])
        report['validation_passed'] = len(report['cases']) == len(args.routes) and all(r.get('acceptance_passed', False) for r in report['cases'])
        report['sources_unchanged'] = all(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha
                                         for name, sha in hashes.items())
        (folder / 'summary.json').write_text(json.dumps(report, indent=2))
        print(json.dumps(row), flush=True)
    print('Report:', folder / 'summary.json', flush=True)
    if not report['operational_success'] or not report['sources_unchanged']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
