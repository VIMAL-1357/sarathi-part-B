"""Replay an existing ambulance pair's immutable routes with targeted history."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))
from saarathi.runner import run


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('result', type=Path)
    parser.add_argument('--nodes', nargs='+', required=True)
    parser.add_argument('--seconds', type=int, default=260)
    parser.add_argument('--classic-lanes', action='store_true', help='Disable sublanes only; keep all vehicle-type attributes')
    parser.add_argument('--priority', action='store_true')
    args = parser.parse_args()
    original = json.loads(args.result.read_text())
    routes = (args.result.parent / 'paired.rou.xml').resolve()
    before = hashlib.sha256(routes.read_bytes()).hexdigest()
    if before != original['routes_sha256']:
        raise ValueError('Route file differs from recorded paired input')
    label = 'ambulance_trace_' + uuid.uuid4().hex[:12]
    metrics = run('maxp', args.seconds, seed=original['seed'], routes=routes,
                  label=label, collision_trace_nodes=args.nodes, collect_emergency=True,
                  classic_lanes=args.classic_lanes, ambulance_priority=args.priority)
    if hashlib.sha256(routes.read_bytes()).hexdigest() != before:
        raise ValueError('Route file changed during replay')
    report = dict(source=str(args.result.resolve()), routes_sha256=before,
                  seed=original['seed'], horizon_s=args.seconds, priority=args.priority, classic_lanes=args.classic_lanes,
                  limitation='Targeted truncated replay for diagnosis, not a drained outcome comparison',
                  metrics=metrics)
    out = args.result.parent / f'{label}.json'
    out.write_text(json.dumps(report, indent=2))
    print('Trace:', out, 'collisions:', metrics['collisions'])


if __name__ == '__main__':
    main()
