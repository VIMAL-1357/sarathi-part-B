"""Five paired seeds, two demand levels; isolated subprocess per route pair."""
import json
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    folder = root / 'experiments/results/old_airport_road/paired_evaluation'
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for scale in (0.6, 1.0):
        for seed in range(101, 106):
            out = folder / f's{seed}_d{scale}'
            out.mkdir(exist_ok=True)
            report = out / 'results.json'
            if not report.exists() or len(json.loads(report.read_text())) != 2:
                result = subprocess.run([sys.executable, 'pilot_real_corridor.py',
                    '--seed', str(seed), '--demand', str(scale), '--seconds', '700',
                    '--output', str(out)], cwd=root, capture_output=True, text=True)
                (out / 'run.log').write_text(result.stdout + result.stderr)
                if result.returncode:
                    failed = [dict(seed=seed, demand=scale, controller=c, status='failed',
                                   error='Pair subprocess failed; inspect run.log')
                              for c in ('maxp', 'message_maxp')]
                    report.write_text(json.dumps(failed, indent=2))
            rows.extend(json.loads(report.read_text()))
            (folder / 'results.json').write_text(json.dumps(rows, indent=2))
            print('PROGRESS', len(rows), '/20', json.dumps(rows[-2:]), flush=True)


if __name__ == '__main__':
    main()
