"""Diagnostic ablation on existing routes; does not replace mixed-traffic assumptions."""
import os
from pathlib import Path
import sys
import json
import argparse

ROOT = Path(__file__).resolve().parent
os.environ['SAARATHI_SCENARIO'] = str(ROOT / 'scenarios/old_airport_road/corridor.yaml')
sys.path.insert(0, str(ROOT / 'src'))
from saarathi.runner import run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--trace', action='store_true')
    args = ap.parse_args()
    folder = ROOT / 'experiments/results/old_airport_road/paired_evaluation'
    routes = folder / 's104_d1.0/shared.rou.xml'
    metrics = run('maxp', 230 if args.trace else 700, seed=104, routes=routes, profile='lane_disciplined',
                  label='s104_d1_lane_behavior_trace' if args.trace else 's104_d1_lane_behavior_diagnostic',
                  collision_trace_nodes=('13392488511', 'cluster_13392488509_347261831') if args.trace else ())
    out = ROOT / 'experiments/results/old_airport_road' / ('behavior_trace.json' if args.trace else 'behavior_diagnostic.json')
    out.write_text(json.dumps(metrics, indent=2))
    print(json.dumps({k: metrics[k] for k in ('completed_trips', 'delay_s', 'collisions', 'junction_collisions')}))


if __name__ == '__main__':
    main()
