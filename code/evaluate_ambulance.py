"""Paired ambulance pilot sweep including deliberately late, censored arrivals."""
import json
from pathlib import Path
import subprocess
import sys
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--full-drain', action='store_true', help='Early-insertion cases with up to 1800 seconds to drain')
    args = ap.parse_args()
    root = Path(__file__).resolve().parent
    folder = root / 'experiments/results' / ('ambulance_drain_validation' if args.full_drain else 'ambulance_validation')
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in (201, 202):
        for demand in (0.3, 0.6):
            for departure in ((120,) if args.full_drain else (120, 580)):
                out = folder / f's{seed}_d{demand}_t{departure}'
                out.mkdir(exist_ok=True)
                result = subprocess.run([sys.executable, 'pilot_ambulance.py', '--seed', str(seed),
                    '--demand', str(demand), '--departure', str(departure), '--output', str(out),
                    '--max-seconds', '1800' if args.full_drain else '600'],
                    cwd=root, text=True, capture_output=True)
                (out / 'run.log').write_text(result.stdout + result.stderr)
                row = ({k:v for k,v in json.loads((out / 'results.json').read_text()).items() if k != 'runs'}
                       if result.returncode == 0 else dict(seed=seed, demand=demand, departure=departure, status='failed'))
                rows.append(row)
                (folder / 'summary.json').write_text(json.dumps(rows, indent=2))
                print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
