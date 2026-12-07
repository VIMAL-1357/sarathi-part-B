"""Matched pilot: freeze policy and demand, vary message retention only."""
import json
from pathlib import Path
import subprocess
import sys
import argparse


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--controller', choices=('ppo', 'message_maxp'), default='ppo')
    args = ap.parse_args()
    root = Path(__file__).resolve().parent
    folder = root / 'experiments/results' / ('message_windows_' + args.controller)
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for seed in (101, 102):
        for window in (5, 15, 30):
            report = folder / f's{seed}_w{window}.json'
            result = subprocess.run([sys.executable, 'diagnose_policy.py',
                '--model', 'models/local_rule_context_v2_1024.zip',
                '--seed', str(seed), '--demand', '0.6', '--seconds', '325',
                '--message-window', str(window), '--controller', args.controller,
                '--output', str(report)],
                cwd=root, capture_output=True, text=True)
            report.with_suffix('.log').write_text(result.stdout + result.stderr)
            row = dict(seed=seed, window=window, status='failed' if result.returncode else 'ok')
            if result.returncode == 0:
                row.update({k: v for k, v in json.loads(report.read_text()).items() if k != 'records'})
            rows.append(row)
            (folder / 'summary.json').write_text(json.dumps(rows, indent=2))
            print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
