"""Independent-seed matched driving-gap diagnostics; original geometry retained."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import uuid

from compare_domlur_driving_models import compare

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--seed', type=int, default=9006)
    args = parser.parse_args()
    folder = ROOT / 'experiments/results/domlur_gap_validation' / uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    model = ROOT / 'experiments/results/multi_area/training/s33_train_silk_board_ppo_stage_e9001_d1.0.zip'
    routes = ROOT / 'experiments/results/domlur_fixed_cutoff700.rou.xml'
    source = dict(model_sha256=hashlib.sha256(model.read_bytes()).hexdigest(),
                  routes_sha256=hashlib.sha256(routes.read_bytes()).hexdigest())
    records = []
    for area in ('domlur', 'domlur_gap1_experiment'):
        output = folder / f'{area}.json'
        command = [sys.executable, 'multi_area_pipeline.py', '--mode', 'eval', '--area', area,
                   '--seed', '33', '--input', str(model), '--eval-seed', str(args.seed),
                   '--demand', '1', '--cutoff', '700', '--drain', '600', '--routes', str(routes),
                   '--classic-lanes', '--trace-node', '287912215', '--report', str(output)]
        process = subprocess.run(command, cwd=ROOT, capture_output=True, encoding='utf-8', errors='replace')
        (folder / f'{area}.log').write_text(process.stdout + process.stderr, encoding='utf-8')
        process.check_returncode()
        result = json.loads(output.read_text())
        records.append(result)
        print(area, {k:result[k] for k in ('eval_seed', 'completed', 'running', 'collision_events', 'teleports', 'fully_drained')}, flush=True)
    report = compare(*records)
    report.update(source, eval_seed=args.seed,
                  scope='Independent simulator seed on fixed routes; no geometry changes and no new unseen-area claim',
                  candidate_safety_passed=records[1]['fully_drained'] and records[1]['collision_events'] == 0 and records[1]['teleports'] == 0)
    report['gap_0_5_s'] = report.pop('baseline')
    report['gap_1_s'] = report.pop('classic_lanes')
    (folder / 'summary.json').write_text(json.dumps(report, indent=2))
    print('Report:', folder / 'summary.json', flush=True)


if __name__ == '__main__':
    main()
