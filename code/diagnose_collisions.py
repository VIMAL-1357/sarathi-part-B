"""Reproduce junction collisions with per-step signal and vehicle history."""
import argparse
from collections import deque
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))
import traci
from saarathi import demand
from saarathi.config import SCENARIO, SCENARIO_DIR, STEP_LENGTH_S
from saarathi.controllers import MaxPressure


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seconds', type=int, default=700)
    ap.add_argument('--seed', type=int, default=9101)
    ap.add_argument('--output', type=Path, default=Path('experiments/results/collision_trace.json'))
    args = ap.parse_args()
    routes = args.output.with_suffix('.routes.xml').resolve()
    routes.parent.mkdir(parents=True, exist_ok=True)
    demand.generate(hours=(8, 9), seed=args.seed, out=routes)
    binary = shutil.which('sumo', path=str(Path(sys.executable).parent)) or shutil.which('sumo')
    history, events, seen = deque(maxlen=20), [], set()
    traci.start([binary, '-c', str(SCENARIO_DIR / 'corridor.sumocfg'),
                 '--route-files', str(routes), '--seed', str(args.seed), '--no-step-log'])
    try:
        controllers = [MaxPressure(tls) for tls in SCENARIO.junction_ids]
        while traci.simulation.getTime() < args.seconds:
            traci.simulationStep()
            t = traci.simulation.getTime()
            vehicles = {v: {'road': traci.vehicle.getRoadID(v),
                           'lane': traci.vehicle.getLaneID(v),
                           'pos': traci.vehicle.getLanePosition(v),
                           'length': traci.vehicle.getLength(v),
                           'route': traci.vehicle.getRoute(v)}
                        for v in traci.vehicle.getIDList()}
            snapshot = {'time': t, 'signals': {c.shell.tls:
                traci.trafficlight.getRedYellowGreenState(c.shell.tls) for c in controllers},
                'vehicles': vehicles}
            history.append(snapshot)
            for collision in traci.simulation.getCollisions():
                pair = (collision.collider, collision.victim)
                if pair in seen:
                    continue
                seen.add(pair)
                events.append({'time': t, 'pair': pair, 'lane': collision.lane,
                    'history': [{**h, 'vehicles': {v: h['vehicles'].get(v) for v in pair}}
                                for h in history]})
            for c in controllers:
                c.step(t, STEP_LENGTH_S)
    finally:
        traci.close()
        routes.unlink(missing_ok=True)
    args.output.write_text(json.dumps({'seed': args.seed, 'seconds': args.seconds,
                                      'events': events}, indent=2))
    for event in events:
        print(json.dumps(event))
    print('unique_collisions', len(events), 'report', args.output)


if __name__ == '__main__':
    main()
