"""Compare matched pre/post priority results without overwriting old evidence."""
import argparse
import json
from pathlib import Path

from summarize_ambulance_routes import assess


def compare(before, after):
    for key in ('seed', 'demand', 'departure', 'max_seconds', 'routes_sha256'):
        if before[key] != after[key]:
            raise ValueError(f'Cannot compare unmatched {key}')
    return dict(seed=before['seed'], routes_sha256=before['routes_sha256'],
                before=dict(ambulance_time_s=before['ambulance_time_on_s'], **assess(before)),
                after=dict(ambulance_time_s=after['ambulance_time_on_s'], **assess(after)),
                limitation='Matched diagnostic case; independent-seed validation remains required')


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    report = compare(json.loads(args.before.read_text()), json.loads(args.after.read_text()))
    out = args.after.parent / 'fix_comparison.json'
    out.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
