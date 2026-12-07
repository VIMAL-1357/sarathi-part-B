"""Paired synthetic ambulance pilot; provisional corridor-wide queue recovery."""
from pathlib import Path
import sys
import json
import argparse
import hashlib
import uuid
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
from saarathi import demand
from saarathi.runner import run
from saarathi.config import RESULTS_DIR
from saarathi.recovery import queue_recovery


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=201)
    ap.add_argument('--demand', type=float, default=0.3)
    ap.add_argument('--departure', type=int, default=120)
    ap.add_argument('--max-seconds', type=int, default=600)
    ap.add_argument('--route-id', default='r0', help='Existing generated route for the ambulance')
    ap.add_argument('--output', type=Path)
    args = ap.parse_args()
    folder = args.output or RESULTS_DIR / 'ambulance_pilot'
    folder.mkdir(parents=True, exist_ok=True)
    routes = demand.generate(hours=(8, 9), seed=args.seed, scale=args.demand, out=folder / 'paired.rou.xml')
    tree = ET.parse(routes)
    root = tree.getroot()
    selected_route = next((r for r in root.findall('route') if r.get('id') == args.route_id), None)
    if selected_route is None:
        ap.error(f'Unknown ambulance route: {args.route_id}')
    for flow in root.findall('flow'):
        flow.set('end', '300')
    ET.SubElement(root, 'vType', id='ambulance_pilot', vClass='emergency', length='5', width='2', maxSpeed='20')
    ET.SubElement(root, 'vehicle', id='ambulance_probe', type='ambulance_pilot', route=args.route_id, depart=str(args.departure))
    tree.write(routes)
    routes_hash = hashlib.sha256(routes.read_bytes()).hexdigest()
    run_id = uuid.uuid4().hex[:12]
    rows = []
    for enabled in (False, True):
        label = f'ambulance_{run_id}_s{args.seed}_d{args.demand}_t{args.departure}_' + ('on' if enabled else 'off')
        result = run('maxp', args.max_seconds, seed=args.seed, routes=routes, label=label,
                     ambulance_priority=enabled, collect_emergency=True)
        if hashlib.sha256(routes.read_bytes()).hexdigest() != routes_hash:
            raise ValueError('Paired route file changed during evaluation')
        trips = ET.parse(RESULTS_DIR / f'tripinfo_{label}.xml').getroot().findall('tripinfo')
        ambulance = next((x for x in trips if x.get('id') == 'ambulance_probe'), None)
        regular = {x.get('id'): float(x.get('timeLoss')) for x in trips if x.get('id') != 'ambulance_probe'}
        rows.append(dict(priority=enabled, metrics=result, ambulance=dict(ambulance.attrib) if ambulance is not None else None, regular_loss=regular,
                         regular_unfinished=sum(float(x.get('arrival')) < 0 for x in trips if x.get('id') != 'ambulance_probe')))
    off, on = rows
    common = set(off['regular_loss']) & set(on['regular_loss'])
    delta = sum(on['regular_loss'][v] - off['regular_loss'][v] for v in common)
    arrival = float(on['ambulance']['arrival']) if on['ambulance'] else -1.
    recovery = queue_recovery(off['metrics']['queue_series'], on['metrics']['queue_series'],
        arrival, args.max_seconds, reference_drained=off['metrics']['unfinished_vehicles']==0,
        treatment_drained=on['metrics']['unfinished_vehicles']==0)
    completed_duration = lambda row: float(row['ambulance']['duration']) if row['ambulance'] and float(row['ambulance']['arrival']) >= 0 else None
    regular_cost_complete = (not off['regular_unfinished'] and not on['regular_unfinished']
                             and set(off['regular_loss']) == set(on['regular_loss'])
                             and off['metrics']['unfinished_vehicles'] == 0
                             and on['metrics']['unfinished_vehicles'] == 0)
    safety_clean = all(row['metrics']['collisions'] == 0 and row['metrics'].get('junction_collisions', 0) == 0
                       and row['metrics']['teleports'] == 0 for row in rows)
    summary = dict(seed=args.seed, demand=args.demand, departure=args.departure,
                   ambulance_route_id=args.route_id, ambulance_route_edges=selected_route.get('edges'),
                   routes_sha256=routes_hash, run_id=run_id,
                   paired_regular_cost_complete=regular_cost_complete,
                   safety_clean=safety_clean,
                   acceptance_passed=safety_clean and regular_cost_complete and all(completed_duration(row) is not None for row in rows),
                   demand_cutoff_s=300, max_seconds=args.max_seconds,
                   off_fully_drained=off['metrics']['unfinished_vehicles']==0,
                   on_fully_drained=on['metrics']['unfinished_vehicles']==0,
                   ambulance_time_off_s=completed_duration(off),
                   ambulance_time_on_s=completed_duration(on),
                   ambulance_off_censored=completed_duration(off) is None,
                   ambulance_on_censored=completed_duration(on) is None,
                   regular_off_unfinished=off['regular_unfinished'], regular_on_unfinished=on['regular_unfinished'],
                   regular_common_trips=len(common), extra_time_loss_s=delta,
                   recovery_s=recovery, recovery_censored=recovery is None,
                   recovery_definition='Corridor queue within 10% + 1 PCU of paired no-priority queue for 30 consecutive seconds',
                   limitation='Single-seed synthetic pilot; unfinished-trip loss is censored; travel-time benefit alone does not establish safe operation', runs=rows)
    (folder / 'results.json').write_text(json.dumps(summary, indent=2))
    print(json.dumps({k:v for k,v in summary.items() if k != 'runs'}))


if __name__ == '__main__':
    main()
