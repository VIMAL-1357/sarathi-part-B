"""Reduced two-vehicle probe initialized from a recorded pre-collision snapshot.

This is a controlled diagnostic, not an exact replay of the surrounding traffic.
"""
from collections import deque
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import uuid
import xml.etree.ElementTree as ET

import traci
from junction_wait_diagnostic import JunctionWaitDiagnostic

ROOT = Path(__file__).resolve().parent


def pose(vehicle):
    return dict(road=traci.vehicle.getRoadID(vehicle), lane=traci.vehicle.getLaneID(vehicle),
                position=traci.vehicle.getLanePosition(vehicle),
                lateral=traci.vehicle.getLateralLanePosition(vehicle),
                xy=traci.vehicle.getPosition(vehicle), angle=traci.vehicle.getAngle(vehicle),
                speed=traci.vehicle.getSpeed(vehicle), length=traci.vehicle.getLength(vehicle),
                width=traci.vehicle.getWidth(vehicle))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--lead-seconds', type=int, default=4)
    parser.add_argument('--no-advance', action='store_true', help='Diagnostic: wait for existing foes instead of advancing toward conflict')
    parser.add_argument('--local-mode', choices=('wait', 'sham'))
    parser.add_argument('--require-no-collisions', action='store_true', help='Fail the reduced-probe check if an event is recorded')
    parser.add_argument('--require-collision', action='store_true', help='Control case: fail if either gap setting does not reproduce an event')
    args = parser.parse_args()
    if args.no_advance and args.local_mode:
        parser.error('Use either global no-advance or a localized mode')
    if args.require_collision and args.require_no_collisions:
        parser.error('Collision expectations are mutually exclusive')
    source = ROOT / 'experiments/results/domlur_original_classic_diagnostic.json'
    data = json.loads(source.read_text())
    event = next(e for e in data['collision_details'] if e['time'] == 564. and e['lane'] == ':287912215_3_0')
    snapshot = next((h for h in event['history'] if h['time'] == event['time'] - args.lead_seconds), None)
    if snapshot is None or any(s is None or s['road'].startswith(':') for s in snapshot['vehicles'].values()):
        parser.error('Choose a recorded lead time with both vehicles on external incoming roads')
    scenario = ROOT / 'scenarios/domlur'
    folder = ROOT / 'experiments/results/junction_pair' / uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    binary = shutil.which('sumo', path=str(Path(sys.executable).parent)) or shutil.which('sumo')
    if not binary:
        raise FileNotFoundError('SUMO is not beside Python or on PATH')
    results = []
    for gap in (0.5, 1.0):
        out = folder / f'gap_{gap}'
        out.mkdir()
        types = ET.parse(scenario / 'vtypes.add.xml')
        for vehicle in types.getroot().findall('vType'):
            vehicle.set('jmTimegapMinor', str(gap))
            if args.no_advance:
                vehicle.set('jmAdvance', '0')
        if args.local_mode:
            for vehicle in list(types.getroot().findall('vType')):
                clone = copy.deepcopy(vehicle)
                clone.set('id', vehicle.get('id') + '@local_wait')
                clone.set('jmAdvance', '0' if args.local_mode == 'wait' else '1')
                types.getroot().append(clone)
        types.write(out / 'types.add.xml')
        routes = ET.Element('routes')
        for vehicle, state in snapshot['vehicles'].items():
            index = state['route'].index(state['road'])
            ET.SubElement(routes, 'route', id=vehicle, edges=' '.join(state['route'][index:index + 2]))
            ET.SubElement(routes, 'vehicle', id=vehicle, type=state['type'], route=vehicle,
                          depart='0', departLane=state['lane'].rsplit('_', 1)[1],
                          departPos=str(state['position']), departPosLat=str(state['lateral']), departSpeed='0')
        ET.ElementTree(routes).write(out / 'routes.rou.xml')
        history, events, seen = deque(maxlen=12), [], set()
        frames = []
        traci.start([binary, '-c', str(scenario / 'corridor.sumocfg'),
                     '--route-files', str(out / 'routes.rou.xml'), '--additional-files', str(out / 'types.add.xml'),
                     '--lateral-resolution', '-1', '--seed', str(data['eval_seed']), '--no-step-log'])
        try:
            traci.simulationStep()
            if set(traci.vehicle.getIDList()) != set(snapshot['vehicles']):
                raise ValueError('Both source vehicles must insert at the initial positions')
            for vehicle, state in snapshot['vehicles'].items():
                traci.vehicle.setPreviousSpeed(vehicle, state['speed'])
            local_wait = JunctionWaitDiagnostic(scenario / 'corridor.net.xml', '287912215') if args.local_mode else None
            if local_wait:
                local_wait.step()
            initialized = {v: pose(v) for v in traci.vehicle.getIDList()}
            while traci.simulation.getTime() < 40 and traci.simulation.getMinExpectedNumber():
                traci.simulationStep()
                if local_wait:
                    local_wait.step()
                frame = dict(time_s=traci.simulation.getTime(), vehicles={v: pose(v) for v in traci.vehicle.getIDList()})
                history.append(frame)
                frames.append(frame)
                for collision in traci.simulation.getCollisions():
                    key = (collision.collider, collision.victim)
                    if key not in seen:
                        seen.add(key)
                        events.append(dict(time_s=frame['time_s'], lane=collision.lane,
                                           collider=collision.collider, victim=collision.victim, history=list(history)))
        finally:
            traci.close()
        result = dict(gap_s=gap, no_advance=args.no_advance, local_mode=args.local_mode,
                      local_swaps=local_wait.summary() if local_wait else None,
                      initialized=initialized, collision_events=len(events), events=events, frames=frames)
        (out / 'result.json').write_text(json.dumps(result, indent=2))
        results.append({k:v for k,v in result.items() if k not in ('events', 'frames')})
        print('gap', gap, 'collisions', len(events), flush=True)
    report = dict(source=str(source), source_snapshot=snapshot, source_collision_time_s=event['time'],
                  network_sha256=hashlib.sha256((scenario / 'corridor.net.xml').read_bytes()).hexdigest(),
                  results=results,
                  limitation='Reduced pair only; surrounding traffic, sampled speed factors and exact yaw history are not preserved. Initial speed is imposed once, then normal SUMO behavior resumes.')
    (folder / 'summary.json').write_text(json.dumps(report, indent=2))
    print('Report:', folder / 'summary.json')
    if args.require_no_collisions and any(r['collision_events'] for r in results):
        raise SystemExit(1)
    if args.require_collision and any(not r['collision_events'] for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
