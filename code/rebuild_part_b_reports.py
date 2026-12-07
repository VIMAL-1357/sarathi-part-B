"""One-command rebuild of final Part B statistics, cost tables and scope evidence."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--require-final-complete', action='store_true')
    args = parser.parse_args()
    batches = sorted((ROOT / 'experiments/results/final_part_b').glob('*/plan.json'))
    completed = []
    for plan in batches:
        if not (plan.parent / 'progress.json').exists():
            continue
        subprocess.run([sys.executable, 'summarize_final_part_b.py', str(plan.parent)], cwd=ROOT, check=True)
        completed.append(json.loads((plan.parent / 'summary.json').read_text())['protocol_complete'])
    for script in ('summarize_ambulance_routes.py', 'summarize_ppo_ambulance.py',
                   'build_part_b_acceptance.py', 'part_b_status.py'):
        result = subprocess.run([sys.executable, script], cwd=ROOT, capture_output=True,
                                encoding='utf-8', errors='replace')
        if result.returncode:
            print(result.stdout + result.stderr)
            raise SystemExit(result.returncode)
        print(script, 'rebuilt')
    if args.require_final_complete and (not completed or not all(completed)):
        raise SystemExit('Final protocol is incomplete; stress outcomes are retained separately from operational failures')


if __name__ == '__main__':
    main()
