"""Exploratory scoring sweep on a single tuning seed; not validation evidence."""
import json
from pathlib import Path
import subprocess
import sys


def main():
    root = Path(__file__).resolve().parent
    folder = root / 'experiments/results/message_scoring_tuning'
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for horizon in (15, 30):
        for weight in (0.5, 1.0):
            report = folder / f'h{horizon}_w{weight}.json'
            command = [sys.executable, 'diagnose_policy.py', '--controller', 'message_maxp',
                       '--seconds', '325', '--seed', '101', '--demand', '0.6',
                       '--message-window', '5', '--arrival-horizon', str(horizon),
                       '--message-weight', str(weight), '--output', str(report)]
            result = subprocess.run(command, cwd=root, text=True, capture_output=True)
            report.with_suffix('.log').write_text(result.stdout + result.stderr)
            row = dict(horizon=horizon, weight=weight, status='failed' if result.returncode else 'ok')
            if not result.returncode:
                row.update({k: v for k, v in json.loads(report.read_text()).items() if k != 'records'})
            rows.append(row)
            (folder / 'summary.json').write_text(json.dumps(rows, indent=2))
            print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
