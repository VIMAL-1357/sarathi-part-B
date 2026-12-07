"""Single-seed engineering pilot with one immutable shared route file."""
import os
from pathlib import Path
import sys
import json
import hashlib
import argparse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios/old_airport_road/corridor.yaml')
os.environ['PATH'] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get('PATH', '')
sys.path.insert(0, str(ROOT / 'src'))
from saarathi import demand
from saarathi.runner import run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=101)
    ap.add_argument('--demand', type=float, default=0.6)
    ap.add_argument('--seconds', type=int, default=700)
    ap.add_argument('--output', type=Path, default=ROOT / 'experiments/results/old_airport_road/path_pilot')
    args = ap.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    routes = demand.generate(hours=(8, 9), seed=args.seed, scale=args.demand, out=out / 'shared.rou.xml')
    digest = hashlib.sha256(routes.read_bytes()).hexdigest()
    scheduled = sum(float(v.get('depart')) < args.seconds for v in ET.parse(routes).getroot().findall('vehicle'))
    rows = []
    for controller in ('maxp', 'message_maxp'):
        try:
            assert hashlib.sha256(routes.read_bytes()).hexdigest() == digest
            metrics = run(controller, args.seconds, seed=args.seed, routes=routes,
                          label=f'real_path_{controller}_s{args.seed}_d{args.demand}')
            metrics['scheduled_before_cutoff'] = scheduled
            metrics['insertion_backlog'] = max(0, scheduled - metrics['vehicles'])
            metrics['running_vehicles'] = metrics['vehicles'] - metrics['completed_trips']
            row = dict(controller=controller, seed=args.seed, demand=args.demand,
                       seconds=args.seconds, routes_sha256=digest, status='ok', **metrics)
        except Exception as exc:
            row = dict(controller=controller, seed=args.seed, demand=args.demand,
                       status='failed', error=str(exc))
        rows.append(row)
        (out / 'results.json').write_text(json.dumps(rows, indent=2))
        print('RESULT', json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
