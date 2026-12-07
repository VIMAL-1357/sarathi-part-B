"""Pilot coverage audit over seeds and demand; does not alter policy or messages."""
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from saarathi.config import MIN_GREEN_S


def main():
    root = Path(__file__).resolve().parent
    folder = root / 'experiments/results/opportunity_audit'
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for demand in (0.6, 1.0):
        for seed in (101, 102):
            report = folder / f's{seed}_d{demand}.json'
            command = [sys.executable, str(root / 'diagnose_policy.py'),
                       '--model', 'models/local_rule_context_v2_1024.zip',
                       '--seconds', '325', '--seed', str(seed), '--demand', str(demand),
                       '--output', str(report)]
            result = subprocess.run(command, cwd=root, capture_output=True, text=True)
            (report.with_suffix('.log')).write_text(result.stdout + result.stderr)
            row = dict(seed=seed, demand=demand, status='failed' if result.returncode else 'ok')
            if not result.returncode:
                data = json.loads(report.read_text())
                records = data['records']
                legal = [r for r in records if not r['blocked_by_transition']
                         and r['time_in_green'] >= MIN_GREEN_S and not r['forced_rotation']]
                row.update(choices=data['choices'], decisions=len(records),
                           disagreements=data['different_targets'],
                           legal_disagreements=sum(r['local_target'] != r['message_target'] for r in legal))
            rows.append(row)
            (folder / 'summary.json').write_text(json.dumps(rows, indent=2))
            print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
